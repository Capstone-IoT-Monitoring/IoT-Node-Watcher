import json
import os
import time
import threading

import paho.mqtt.client as mqtt

from sonoff_device import SonoffDevice


MQTT_BROKER = os.getenv("MQTT_BROKER", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))

DEVICE_ID = "10018a2b3c"

TELEMETRY_TOPIC = f"iot/sensors/{DEVICE_ID}/telemetry"
COMMAND_TOPIC = f"iot/sensors/{DEVICE_ID}/command"


device = SonoffDevice()


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("[SONOFF] Connected to MQTT broker", flush=True)
        client.subscribe(COMMAND_TOPIC)
    else:
        print("[SONOFF] MQTT connection failed", flush=True)


def on_message(client, userdata, message):
    try:
        command = message.payload.decode().strip().lower()

        device.set_switch(command)

        print(f"[SONOFF] Switch set to {command}", flush=True)

    except Exception as e:
        print(f"[SONOFF] Command error: {e}", flush=True)


client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2
)

client.on_connect = on_connect
client.on_message = on_message


def publish_telemetry():
    while True:
        try:
            payload = {
                "error": 0,
                "msg": "",
                "data": {
                    "thingList": [
                        {
                            "itemType": 1,
                            "itemData": {
                                "name": device.name,
                                "deviceid": device.device_id,
                                "online": device.online,
                                "params": device.get_status()
                            }
                        }
                    ]
                }
            }

            client.publish(
                TELEMETRY_TOPIC,
                json.dumps(payload)
            )

            print("[SONOFF] Telemetry published", flush=True)

        except Exception as e:
            print(f"[SONOFF] Publishing error: {e}", flush=True)

        time.sleep(3)


def main():
    while True:
        try:
            client.connect(MQTT_BROKER, MQTT_PORT, 60)
            break
        except Exception as e:
            print(f"[SONOFF] Waiting for MQTT broker: {e}", flush=True)
            time.sleep(3)

    client.loop_start()

    try:
        publish_telemetry()
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()