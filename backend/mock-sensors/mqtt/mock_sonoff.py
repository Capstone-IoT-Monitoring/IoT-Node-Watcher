
import asyncio
import random
import json

import paho.mqtt.client as mqtt

from contextlib import asynccontextmanager
from fastapi import FastAPI


# MQTT configuration
MQTT_BROKER = "localhost"
MQTT_PORT = 1883

DEVICE_ID = "sonoff-mock-001"

TELEMETRY_TOPIC = f"iot/sensors/{DEVICE_ID}/telemetry"
COMMAND_TOPIC = f"iot/sensors/{DEVICE_ID}/command"


# Simulated Sonoff device
device = {
    "id": DEVICE_ID,
    "type": "temperature_humidity",
    "online": True,
    "name": "Test Sonoff THR316",
    "status": {
        "temperature": {
            "celsius": 24.0
        },
        "humidity": {
            "percentage": 55.0
        },
        "relay": {
            "output": False
        }
    }
}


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

        # Listen for commands from Home Hub
        client.subscribe(COMMAND_TOPIC, qos=1)

        # Publish initial device state
        publish_telemetry()


def on_message(client, userdata, message):
    """Handle commands received from Home Hub."""

    try:
        command = json.loads(message.payload.decode())

        print("Received command:", command)

        relay = device["status"]["relay"]

        if "relay" in command:
            relay["output"] = bool(command["relay"])

            print(
                "Relay state changed:",
                "ON" if relay["output"] else "OFF"
            )

            # Immediately report updated device state
            publish_telemetry()

        else:
            print("Unknown command")

    except Exception as error:
        print("Command processing failed:", error)


async def simulate_device():
    """Continuously simulate environmental measurements."""

    temperature = device["status"]["temperature"]
    humidity = device["status"]["humidity"]

    while True:

        # Gradual temperature fluctuations
        temperature["celsius"] = round(
            max(18, min(40,
                temperature["celsius"] +
                random.uniform(-0.2, 0.25)
            )),
            2
        )

        # Gradual humidity fluctuations
        humidity["percentage"] = round(
            max(25, min(85,
                humidity["percentage"] +
                random.uniform(-0.8, 0.8)
            )),
            2
        )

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
