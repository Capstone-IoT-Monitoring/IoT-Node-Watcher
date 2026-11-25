import asyncio
import random
import json

import paho.mqtt.client as mqtt

from contextlib import asynccontextmanager
from fastapi import FastAPI


# MQTT configuration
MQTT_BROKER = "mosquitto"
MQTT_PORT = 1883

DEVICE_ID = "10018a2b3c"

TELEMETRY_TOPIC = f"iot/sensors/{DEVICE_ID}/telemetry"
COMMAND_TOPIC = f"iot/sensors/{DEVICE_ID}/command"


# Simulated Sonoff device (eWeLink API v2 schema)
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
                    "extra": {
                        "uiid": 181,
                        "model": "THR316"
                    },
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
    return device["data"]["thingList"]["itemData"]["params"]


mqtt_client = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    client_id="mock-sonoff"
)


def publish_telemetry():
    """Publish current device measurements."""
    payload = json.dumps(device)

    mqtt_client.publish(
        TELEMETRY_TOPIC,
        payload,
        qos=1,
        retain=True
    )

    print("Published telemetry:", payload)


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Sonoff connected to MQTT broker")
        client.subscribe(COMMAND_TOPIC, qos=1)
        publish_telemetry()


def on_message(client, userdata, message):
    """Handle commands received from Home Hub."""
    try:
        command = json.loads(message.payload.decode())
        print("Received command:", command)

        params = get_params()

        # Support {"params": {"switch": "on"}}, {"switch": "on"}, or {"relay": true}
        if "params" in command and "switch" in command["params"]:
            new_state = command["params"]["switch"]
        elif "switch" in command:
            new_state = command["switch"]
        elif "relay" in command:
            new_state = "on" if bool(command["relay"]) else "off"
        else:
            print("Unknown command format")
            return

        if new_state in ("on", "off"):
            params["switch"] = new_state
            print("Relay state changed:", new_state.upper())
            publish_telemetry()
        else:
            print("Invalid switch value:", new_state)

    except Exception as error:
        print("Command processing failed:", error)


async def simulate_device():
    """Continuously simulate environmental measurements."""
    params = get_params()

    while True:
        current_temp = float(params["currentTemperature"])
        current_hum = float(params["currentHumidity"])

        # Gradual temperature fluctuations (stored as string in eWeLink v2)
        new_temp = round(
            max(18.0, min(40.0, current_temp + random.uniform(-0.2, 0.25))),
            2
        )
        params["currentTemperature"] = str(new_temp)

        # Gradual humidity fluctuations (stored as string in eWeLink v2)
        new_hum = round(
            max(25.0, min(85.0, current_hum + random.uniform(-0.8, 0.8))),
            2
        )
        params["currentHumidity"] = str(new_hum)

        publish_telemetry()
        await asyncio.sleep(2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    mqtt_client.on_connect = on_connect
    mqtt_client.on_message = on_message

    mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)
    mqtt_client.loop_start()

    task = asyncio.create_task(simulate_device())

    yield

    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass

    mqtt_client.loop_stop()
    mqtt_client.disconnect()


app = FastAPI(
    title="Mock Sonoff THR316",
    lifespan=lifespan
)


@app.get("/")
def home():
    return {
        "message": "Mock Sonoff THR316 is running",
        "device_id": DEVICE_ID
    }
