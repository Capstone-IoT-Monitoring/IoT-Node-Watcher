
import requests
import json
import time
import threading
import paho.mqtt.client as mqtt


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
RECEIVER_URL = "http://16.54.235.108:8000/sensor"


# ==========================================
# Cloud forwarding
# ==========================================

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
    """Continuously retrieve Shelly device measurements."""

    while True:
        try:
            response = requests.post(
                SHELLY_URL,
                json={
                    "ids": [SHELLY_DEVICE_ID],
                    "select": ["status"]
                },
                timeout=5
            )

            response.raise_for_status()

            sensor_data = response.json()

            if not sensor_data:
                print("[SHELLY] No device data returned")

            else:
                device = sensor_data[0]

                print(
                    "[SHELLY] Received telemetry:",
                    device["id"]
                )

                forward_to_cloud(device)

        except requests.RequestException as error:
            print("[SHELLY] Request failed:", error)

        time.sleep(3)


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
    """Receive Sonoff telemetry through MQTT."""

    try:
        device = json.loads(
            message.payload.decode("utf-8")
        )

        print(
            "[SONOFF] Received telemetry:",
            device["id"]
        )

        forward_to_cloud(device)

    except Exception as error:
        print("[SONOFF] Message processing failed:", error)


# ==========================================
# Sonoff MQTT commands
# ==========================================

def control_sonoff(client, command):
    """Send relay ON/OFF commands to Sonoff."""

    if command not in ["on", "off"]:
        print("Invalid command")
        return

    payload = {
        "relay": command == "on"
    }

    result = client.publish(
        SONOFF_COMMAND_TOPIC,
        json.dumps(payload),
        qos=1
    )

    result.wait_for_publish()

    print(
        "[SONOFF] Command published:",
        command.upper()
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
    print("       MOCK HOME HUB")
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
