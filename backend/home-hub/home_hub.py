
import os
import requests
import threading
import copy

from communication.device_connection import DeviceConnection
from communication.http_client import HTTPClient
from communication.mqtt_client import MQTTClient
from normalization.data_normalizer import DataNormalizer


class HomeHub:

    def __init__(self):

        # ======================================
        # Configuration
        # ======================================

        self.receiver_url = os.getenv(
            "RECEIVER_URL",
            "http://35.183.22.46:8000/sensor"
        )

        # Shelly HTTP connection
        self.shelly_connection = DeviceConnection(
            device_id="shelly-mock-001",
            protocol="HTTP",
            endpoint=os.getenv(
                "SHELLY_URL",
                "http://mock-shelly:8001/v2/devices/api/get"
            )
        )

        # Sonoff MQTT connection
        self.sonoff_connection = DeviceConnection(
            device_id="10018a2b3c",
            protocol="MQTT",
            broker=os.getenv("MQTT_BROKER", "mosquitto"),
            port=int(os.getenv("MQTT_PORT", 1883)),
            telemetry_topic="iot/sensors/+/telemetry",
            command_topic="iot/sensors/10018a2b3c/command"
        )

        # ======================================
        # Communication clients
        # ======================================

        self.http_client = HTTPClient()

        self.mqtt_client = MQTTClient(
            message_handler=self.process_sonoff
        )

        # ======================================
        # Data normalization
        # ======================================

        self.data_normalizer = DataNormalizer()

        # ======================================
        # Telemetry filtering
        # ======================================

        self.last_forwarded_state = {}

        self.numeric_thresholds = {
            "temperature_c": 0.5,
            "humidity_pct": 1.0
        }

        self.state_fields = ("online",)

        self.state_lock = threading.Lock()

        # ======================================
        # Thread management
        # ======================================

        self.stop_event = threading.Event()
        self.shelly_thread = None

    # ==========================================
    # Initialization
    # ==========================================

    def start(self):
        """Initialize communication clients and start integrations."""

        print("\n================================", flush=True)
        print("HOME HUB", flush=True)
        print("================================", flush=True)
        print("Shelly integration: HTTP polling", flush=True)
        print("Sonoff integration: MQTT", flush=True)
        print("Cloud integration: HTTP POST", flush=True)
        print("--------------------------------", flush=True)

        # Initialize HTTP client
        self.http_client.connect(self.shelly_connection)

        # Initialize MQTT client
        self.mqtt_client.connect(self.sonoff_connection)

        # Start Shelly polling in background thread
        self.shelly_thread = threading.Thread(
            target=self.poll_shelly,
            daemon=True
        )

        self.shelly_thread.start()

        print("[HUB] Home Hub started", flush=True)

    # ==========================================
    # Cloud forwarding
    # ==========================================

    def forward_to_cloud(self, device: dict) -> bool:
        """Forward normalized telemetry to the cloud receiver."""

        try:
            response = requests.post(
                self.receiver_url,
                json=device,
                timeout=5
            )

            response.raise_for_status()

            print(
                f"[CLOUD] Device: {device.get('id')} | "
                f"Status: {response.status_code}",
                flush=True
            )

            return True

        except requests.RequestException as error:

            print(
                "[CLOUD] Forwarding failed:",
                error,
                flush=True
            )

            return False

    # ==========================================
    # Telemetry filtering
    # ==========================================

    def should_forward(self, current: dict) -> bool:
        """Determine whether telemetry should be forwarded."""

        device_id = current["id"]

        with self.state_lock:

            previous = self.last_forwarded_state.get(device_id)

            # Forward first reading
            if previous is None:
                return True

            # Check device state changes
            for field in self.state_fields:

                if current.get(field) != previous.get(field):
                    return True

            current_values = current.get("values", {})
            previous_values = previous.get("values", {})

            # Check numeric measurement changes
            for field, threshold in self.numeric_thresholds.items():

                curr_val = current_values.get(field)
                prev_val = previous_values.get(field)

                # Detect missing/new measurements
                if (curr_val is None) != (prev_val is None):
                    return True

                if curr_val is not None and prev_val is not None:

                    delta = abs(
                        float(curr_val) - float(prev_val)
                    )

                    print(
                        f"[DEBUG] {device_id} | "
                        f"{field}: {prev_val} -> {curr_val} | "
                        f"Delta: {delta}",
                        flush=True
                    )

                    if delta >= threshold:
                        return True

            return False

    def process_telemetry(self, normalized_data: dict):
        """Filter normalized telemetry and forward significant changes."""

        if self.should_forward(normalized_data):

            print(
                f"[HUB] Forwarding update for "
                f"{normalized_data['id']}: {normalized_data}",
                flush=True
            )

            success = self.forward_to_cloud(normalized_data)

            # Update previous state only after successful forwarding
            if success:

                with self.state_lock:

                    self.last_forwarded_state[
                        normalized_data["id"]
                    ] = copy.deepcopy(normalized_data)

        else:

            print(
                f"[HUB] Skipped forwarding "
                f"{normalized_data['id']} "
                f"(no significant changes)",
                flush=True
            )

    # ==========================================
    # Shelly HTTP integration
    # ==========================================

    def poll_shelly(self):
        """Retrieve and process Shelly telemetry through HTTP."""

        print("[SHELLY] Starting HTTP polling...", flush=True)

        while not self.stop_event.is_set():

            try:

                # Retrieve raw Shelly data from separate container
                sensor_data = self.http_client.get_device_data()

                if not sensor_data or not isinstance(sensor_data, list):

                    print(
                        "[SHELLY] No valid device data returned:",
                        sensor_data,
                        flush=True
                    )

                else:

                    device_data = sensor_data[0]

                    # Normalize vendor-specific data
                    normalized_data = self.data_normalizer.normalize_shelly(
                        device_data,
                        self.shelly_connection.device_id,
                        "Test Smart Plug"
                    )

                    # Filter and forward
                    self.process_telemetry(normalized_data)

            except requests.RequestException as error:

                print(
                    "[SHELLY] HTTP request failed:",
                    error,
                    flush=True
                )

            except (KeyError, ValueError, TypeError) as error:

                print(
                    "[SHELLY] Invalid payload:",
                    error,
                    flush=True
                )

            # Wait 3 seconds, or stop immediately if requested
            self.stop_event.wait(3)

    # ==========================================
    # Sonoff MQTT integration
    # ==========================================

    def process_sonoff(self, payload: dict):
        """Process incoming Sonoff MQTT telemetry."""

        try:

            # Check device errors
            if payload.get("error", 0) != 0:

                print(
                    "[SONOFF] Device reported error:",
                    payload.get("msg"),
                    flush=True
                )

                return

            # Extract device information
            thing_list = payload.get(
                "data", {}
            ).get("thingList", [])

            if not thing_list:

                print(
                    "[SONOFF] Empty thingList in payload",
                    flush=True
                )

                return

            item_data = thing_list[0]["itemData"]

            # Normalize vendor-specific data
            normalized_data = self.data_normalizer.normalize_sonoff(
                item_data,
                self.sonoff_device.device_id,
                self.sonoff_device.name
            )

            # Filter and forward
            self.process_telemetry(normalized_data)

        except (KeyError, ValueError, TypeError) as error:

            print(
                "[SONOFF] Message processing failed:",
                error,
                flush=True
            )

    # ==========================================
    # Sonoff commands
    # ==========================================

    def control_sonoff(self, command: str):
        """Send relay commands through MQTT."""

        if command not in ("on", "off"):
            print("[HUB] Invalid Sonoff command", flush=True)
            return

        self.mqtt_client.publish_command(command)

    # ==========================================
    # Shutdown
    # ==========================================

    def stop(self):
        """Stop all integrations and release resources."""

        print("\n[HUB] Shutting down...", flush=True)

        self.stop_event.set()

        if self.shelly_thread is not None:
            self.shelly_thread.join(timeout=5)

        self.http_client.disconnect()
        self.mqtt_client.disconnect()

        print("[HUB] Home Hub stopped", flush=True)
