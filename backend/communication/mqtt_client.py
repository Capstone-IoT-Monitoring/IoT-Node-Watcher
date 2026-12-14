
import json
import paho.mqtt.client as mqtt

from communication.device_communication import DeviceCommunication

class MQTTClient(DeviceCommunication):

    def __init__(self, message_handler):
        self.message_handler = message_handler
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id="mock-home-hub"
        )

        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message

        self.connection = None

    def connect(self, connection):
        self.connection = connection

        self.client.connect(
            connection.broker,
            connection.port,
            60
        )

        self.client.loop_start()

    def on_connect(self, client, userdata, flags, reason_code, properties):

        if reason_code == 0:
            print("[SONOFF] Connected to MQTT broker")

            client.subscribe(
                self.connection.telemetry_topic,
                qos=1
            )

            print(
                "[SONOFF] Subscribed to:",
                self.connection.telemetry_topic
            )

        else:
            print("[SONOFF] MQTT connection failed:", reason_code)

    def on_message(self, client, userdata, message):
        """Pass received telemetry and MQTT topic to the Home Hub."""

        try:
            payload = json.loads(
                message.payload.decode("utf-8")
            )

            print(
                f"[MQTT] Message received on topic: {message.topic}",
                flush=True
            )

            self.message_handler(payload, message.topic)

        except (ValueError, TypeError) as error:
            print("[MQTT] Message processing failed:", error, flush=True)

    def publish_command(self, command: str):
        """Send relay ON/OFF command to Sonoff."""

        normalized_command = command.lower().strip()

        if normalized_command not in ("on", "off"):
            print("[SONOFF] Invalid command:", command)
            return

        payload = {
            "params": {
                "switch": normalized_command
            }
        }

        result = self.client.publish(
            self.connection.command_topic,
            json.dumps(payload),
            qos=1
        )

        result.wait_for_publish()

        print(
            "[SONOFF] Command published:",
            normalized_command.upper()
        )

    def disconnect(self):
        self.client.loop_stop()
        self.client.disconnect()
