
import asyncio
import json
import os
import threading
import time

import paho.mqtt.client as mqtt

from sonoff_device import SonoffDevice


MQTT_BROKER = os.getenv("MQTT_BROKER", "127.0.0.1")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))

DEVICE_ID = "10018a2b3c"

TELEMETRY_TOPIC = f"iot/sensors/{DEVICE_ID}/telemetry"
COMMAND_TOPIC = f"iot/sensors/{DEVICE_ID}/command"

device = SonoffDevice()


def run_simulation():
    asyncio.run(device.simulate())


def on_connect(client, userdata, flags, reason_code, properties):
    print(f"[SONOFF] Connected to MQTT broker: {reason_code}")
    client.subscribe(COMMAND_TOPIC)


def on_message(client, userdata, msg):
    command = msg.payload.decode().lower()

    if command == "on":
        device.set_switch(True)
    elif command == "off":
        device.set_switch(False)

    print(f"[SONOFF] Received command: {command}")


def publish_telemetry(client):
    while True:
        status = device.get_status()

        payload = {
            "data": {
                "thingList": [
                    {
                        "itemData": status
                    }
                ]
            }
        }

        client.publish(TELEMETRY_TOPIC, json.dumps(payload))

        print(f"[SONOFF] Telemetry published: {status}")

        time.sleep(3)


def main():
    simulation_thread = threading.Thread(
        target=run_simulation,
        daemon=True
    )
    simulation_thread.start()

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2
    )

    client.on_connect = on_connect
    client.on_message = on_message

    while True:
        try:
            client.connect(MQTT_BROKER, MQTT_PORT, 60)
            break
        except Exception as error:
            print(f"[SONOFF] MQTT connection failed: {error}")
            time.sleep(3)

    client.loop_start()

    try:
        publish_telemetry(client)
    except KeyboardInterrupt:
        print("[SONOFF] Shutting down...")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
