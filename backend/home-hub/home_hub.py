import requests
import json
import time
import threading
import paho.mqtt.client as mqtt
import copy

# ==========================================
# Configuration
# ==========================================

# Shelly HTTP API
SHELLY_URL = "http://mock-shelly:8001/v2/devices/api/get"
SHELLY_DEVICE_ID = "shelly-mock-001"

# MQTT broker
MQTT_BROKER = "mosquitto"
MQTT_PORT = 1883

# Sonoff MQTT topics
SONOFF_TELEMETRY_TOPIC = "iot/sensors/+/telemetry"
SONOFF_COMMAND_TOPIC = "iot/sensors/sonoff-mock-001/command"

# Cloud receiver
RECEIVER_URL = "http://35.183.22.46:8000/sensor"

# ==========================================
# Cloud forwarding
# ==========================================

# Stores the last forwarded normalized dict for each device_id
last_forwarded_state: dict[str, dict] = {}

NUMERIC_THRESHOLDS = {
    "temperature_c": 0.5,
    "humidity_pct": 1.0,
}

STATE_FIELDS = ("online",)

def should_forward(current: dict) -> bool:
    """Forward first reading, online changes, or metric shifts >= threshold."""

    device_id = current["id"]
    previous = last_forwarded_state.get(device_id)

    if previous is None:
        last_forwarded_state[device_id] = copy.deepcopy(current)
        return True

    # Check online/offline changes
    for field in STATE_FIELDS:
        if current.get(field) != previous.get(field):
            last_forwarded_state[device_id] = copy.deepcopy(current)
            return True

    # Compare nested temperature and humidity
    current_values = current.get("values", {})
    previous_values = previous.get("values", {})

    for field, min_delta in NUMERIC_THRESHOLDS.items():

        curr_val = current_values.get(field)
        prev_val = previous_values.get(field)

        if (curr_val is None) != (prev_val is None):
            last_forwarded_state[device_id] = copy.deepcopy(current)
            return True

        if curr_val is not None and prev_val is not None:
            delta = abs(float(curr_val) - float(prev_val))

            print(
                f"[DEBUG] {device_id} | "
                f"Previous: {previous_values} | "
                f"Current: {current_values}",
                flush=True
            )

            if delta >= min_delta:
                last_forwarded_state[device_id] = copy.deepcopy(current)
                return True

    return False

def forward_to_cloud(device):
    """Forward device telemetry to the cloud server."""

    try:
        response = requests.post(
            RECEIVER_URL,
            json=device,
            timeout=5
        )

        print(
            f"[CLOUD] Device: {device.get('id')} | "
            f"Status: {response.status_code}"
        )

    except requests.RequestException as error:
        print("[CLOUD] Forwarding failed:", error)

# ==========================================
# Shelly HTTP integration
# ==========================================

def poll_shelly():
    """Continuously retrieve, normalize, and filter Shelly measurements."""
    while True:
        try:
            response = requests.post(
                SHELLY_URL,
                json={"ids": [SHELLY_DEVICE_ID], "select": ["status"]},
                timeout=5
            )
            response.raise_for_status()
            sensor_data = response.json()

            if not sensor_data or not isinstance(sensor_data, list):
                print("[SHELLY] No valid device data returned:", sensor_data)
            else:
                device = sensor_data[0]
                status = device.get("status", {})
                switch_status = status.get("switch:0", {})

                if "temperature:0" in status:
                    temp_c = float(status["temperature:0"]["tC"])
                elif "temperature" in switch_status:
                    temp_c = float(switch_status["temperature"]["tC"])
                else:
                    temp_c = None

                normalized_data = normalize_shelly(device)

                if should_forward(normalized_data):
                    print(f"[SHELLY] Forwarding update for {normalized_data['id']}: {normalized_data}")
                    forward_to_cloud(normalized_data)
                else:
                    print(f"[SHELLY] Skipped forwarding {normalized_data['id']}")

        except requests.RequestException as error:
            print("[SHELLY] Request failed:", error)
        except (KeyError, ValueError, TypeError) as error:
            print("[SHELLY] Unexpected payload format:", error)

        time.sleep(3)

def normalize_shelly(device: dict) -> dict:
    """Normalize Shelly HTTP response into the common telemetry format."""

    status = device.get("status", {})
    switch_status = status.get("switch:0", {})

    if "temperature:0" in status:
        temp_c = float(status["temperature:0"]["tC"])
    elif "temperature" in switch_status:
        temp_c = float(switch_status["temperature"]["tC"])
    else:
        temp_c = None

    return {
        "id": device["id"],
        "name": device.get("name"),
        "online": bool(device.get("online", 0)),
        "values": {
            "temperature_c": temp_c
        }
    }

# ==========================================
# Sonoff MQTT integration
# ==========================================

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("[SONOFF] Connected to MQTT broker")

        client.subscribe(
            SONOFF_TELEMETRY_TOPIC,
            qos=1
        )

        print(
            "[SONOFF] Subscribed to:",
            SONOFF_TELEMETRY_TOPIC
        )
    else:
        print("[SONOFF] MQTT connection failed:", reason_code)

def on_message(client, userdata, message):
    """Receive, normalize, and filter Sonoff telemetry through MQTT."""
    try:
        raw_payload = json.loads(message.payload.decode("utf-8"))

        if raw_payload.get("error", 0) != 0:
            print("[SONOFF] Device reported error:", raw_payload.get("msg"))
            return

        thing_list = raw_payload.get("data", {}).get("thingList", [])
        if not thing_list:
            print("[SONOFF] Empty thingList in payload")
            return

        item_data = thing_list[0]["itemData"]
        params = item_data.get("params", {})

        normalized_data = normalize_sonoff(item_data)

        if should_forward(normalized_data):
            print(f"[SONOFF] Forwarding update for {normalized_data['id']}: {normalized_data}")
            forward_to_cloud(normalized_data)
        else:
            print(f"[SONOFF] Skipped forwarding {normalized_data['id']} (delta < 0.5)")

    except (KeyError, ValueError, TypeError, json.JSONDecodeError) as error:
        print("[SONOFF] Message processing failed:", error)

def normalize_sonoff(item_data: dict) -> dict:
    """Normalize Sonoff MQTT payload into the common telemetry format."""

    params = item_data.get("params", {})

    return {
        "id": item_data["deviceid"],
        "name": item_data.get("name"),
        "online": item_data.get("online", False),
        "values": {
            "temperature_c": float(params["currentTemperature"]),
            "humidity_pct": float(params["currentHumidity"])
        }
    }

# ==========================================
# Sonoff MQTT commands
# ==========================================

def control_sonoff(client, command: str):
    """Send relay ON/OFF commands to Sonoff using eWeLink v2 params format."""
    normalized_cmd = command.lower().strip()

    if normalized_cmd not in ("on", "off"):
        print("[SONOFF] Invalid command (must be 'on' or 'off'):", command)
        return

    payload = {
        "params": {
            "switch": normalized_cmd
        }
    }

    result = client.publish(
        SONOFF_COMMAND_TOPIC,
        json.dumps(payload),
        qos=1
    )

    result.wait_for_publish()

    print(
        "[SONOFF] Command published:",
        normalized_cmd.upper()
    )

# ==========================================
# Main Home Hub
# ==========================================

def main():

    # Create MQTT client
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id="mock-home-hub"
    )

    client.on_connect = on_connect
    client.on_message = on_message

    # Connect to MQTT broker
    client.connect(
        MQTT_BROKER,
        MQTT_PORT,
        60
    )

    # Start MQTT network loop
    client.loop_start()

    print("\n================================")
    print("HOME HUB")
    print("================================")
    print("Shelly integration: HTTP polling")
    print("Sonoff integration: MQTT")
    print("Cloud integration: HTTP POST")
    print("--------------------------------")
    print("Commands:")
    print("  on   - Turn Sonoff relay ON")
    print("  off  - Turn Sonoff relay OFF")
    print("  exit - Stop Home Hub")
    print("================================\n")

    # Run Shelly polling in a background thread
    shelly_thread = threading.Thread(
        target=poll_shelly,
        daemon=True
    )

    shelly_thread.start()

    try:
        while True:

            command = input("\nHome Hub> ").strip().lower()

            if command in ["on", "off"]:
                control_sonoff(client, command)

            elif command == "exit":
                break

            else:
                print("Unknown command")

    except KeyboardInterrupt:
        pass

    finally:
        client.loop_stop()
        client.disconnect()

        print("Home Hub stopped")

if __name__ == "__main__":
    main()
