import asyncio
import random
import json
import sys

print("[BOOT] Loading mock_sonoff.py...", flush=True)

import paho.mqtt.client as mqtt
from contextlib import asynccontextmanager
from fastapi import FastAPI

# MQTT configuration
MQTT_BROKER = "mosquitto"
MQTT_PORT = 1883
DEVICE_ID = "10018a2b3c"

TELEMETRY_TOPIC = f"iot/sensors/{DEVICE_ID}/telemetry"
COMMAND_TOPIC = f"iot/sensors/{DEVICE_ID}/command"

device = {
    "error": 0,
    "msg": "",
    "data": {
        "thingList": [
            {
                "itemType": 1,
                "itemData": {
                    "name": "Sonoff THR316",
                    "deviceid": DEVICE_ID,
                    "apikey": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
                    "extra": {"uiid": 181, "model": "THR316"},
                    "online": True,
                    "params": {
                        "switch": "off",
                        "currentTemperature": "24.0",
                        "currentHumidity": "55.0",
                        "tempUnit": 0,
                        "sensorType": "THS01",
                        "autoControlEnabled": 0
                    }
                }
            }
        ]
    }
}


def get_params() -> dict:
    """Helper to access the nested eWeLink params dictionary."""
    # Fixed: thingList is a list, so index [0] is required
    return device["data"]["thingList"][0]["itemData"]["params"]


mqtt_client = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    client_id="mock-sonoff"
)


def publish_telemetry():
    """Publish current device measurements."""
    payload = json.dumps(device)
    info = mqtt_client.publish(TELEMETRY_TOPIC, payload, qos=1, retain=True)
    print(f"[MQTT] Published (rc={info.rc}): temp={get_params()['currentTemperature']}C, switch={get_params()['switch']}", flush=True)


def on_connect(client, userdata, flags, reason_code, properties):
    print(f"[MQTT] on_connect callback fired with reason_code={reason_code}", flush=True)
    if reason_code == 0:
        print("[MQTT] Connected to broker! Subscribing to commands...", flush=True)
        client.subscribe(COMMAND_TOPIC, qos=1)
        publish_telemetry()


def on_disconnect(client, userdata, flags, reason_code, properties):
    print(f"[MQTT] Disconnected from broker (reason_code={reason_code})", flush=True)


def on_message(client, userdata, message):
    """Handle commands received from Home Hub."""
    try:
        command = json.loads(message.payload.decode())
        print("[MQTT] Received command:", command, flush=True)
        params = get_params()

        if "params" in command and "switch" in command["params"]:
            new_state = command["params"]["switch"]
        elif "switch" in command:
            new_state = command["switch"]
        elif "relay" in command:
            new_state = "on" if bool(command["relay"]) else "off"
        else:
            print("[MQTT] Unknown command format", flush=True)
            return

        if new_state in ("on", "off"):
            params["switch"] = new_state
            print(f"[DEVICE] Relay state changed: {new_state.upper()}", flush=True)
            publish_telemetry()
        else:
            print("[DEVICE] Invalid switch value:", new_state, flush=True)

    except Exception as error:
        print("[ERROR] Command processing failed:", error, flush=True)


async def simulate_device():
    """Continuously simulate environmental measurements."""
    print("[LOOP] Starting 2-second telemetry simulation loop...", flush=True)
    params = get_params()
    tick = 0

    while True:
        tick += 1
        current_temp = float(params["currentTemperature"])
        current_hum = float(params["currentHumidity"])

        new_temp = round(max(18.0, min(40.0, current_temp + random.uniform(-0.2, 0.25))), 2)
        params["currentTemperature"] = str(new_temp)

        new_hum = round(max(25.0, min(85.0, current_hum + random.uniform(-0.8, 0.8))), 2)
        params["currentHumidity"] = str(new_hum)

        print(f"[LOOP] Tick #{tick} -> Temp: {new_temp}C, Hum: {new_hum}%", flush=True)
        publish_telemetry()
        await asyncio.sleep(2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("[BOOT] FastAPI lifespan starting up...", flush=True)
    mqtt_client.on_connect = on_connect
    mqtt_client.on_disconnect = on_disconnect
    mqtt_client.on_message = on_message

    print(f"[MQTT] Connecting to {MQTT_BROKER}:{MQTT_PORT}...", flush=True)
    mqtt_client.connect_async(MQTT_BROKER, MQTT_PORT, 60)
    mqtt_client.loop_start()

    task = asyncio.create_task(simulate_device())

    yield

    print("[SHUTDOWN] Stopping simulation task...", flush=True)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass

    mqtt_client.loop_stop()
    mqtt_client.disconnect()


app = FastAPI(title="Mock Sonoff THR316", lifespan=lifespan)


@app.get("/")
def home():
    return {
        "message": "Mock Sonoff THR316 is running",
        "device_id": DEVICE_ID,
        "params": get_params()
    }