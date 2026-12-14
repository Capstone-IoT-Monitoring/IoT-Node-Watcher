
import os
import requests
import threading
import copy

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from communication.device_connection import DeviceConnection
from communication.http_client import HTTPClient
from communication.mqtt_client import MQTTClient
from communication.govee_api_client import GoveeAPIClient

from normalization.data_normalizer import DataNormalizer

from device_registry import DeviceRegistry
from mock_sensors.govee.govee_device import GoveeDevice


class HomeHub:

    def __init__(self):

        # Device registry
        self.device_registry = DeviceRegistry()

        # Govee API client
        self.govee_api_client = GoveeAPIClient()

        # Govee polling thread
        self.govee_thread = None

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
            "humidity_pct": 1.0,
            "brightness_pct": 5.0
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

        # Discover Govee devices
        self.register_govee_devices()

        # Start Govee polling thread
        self.govee_thread = threading.Thread(
            target=self.poll_govee,
            daemon=True
        )

        self.govee_thread.start()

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

    def should_forward(self, data: dict) -> bool:
        device_id = data["id"]
        values = data.get("values", {})

        with self.state_lock:
            previous = self.last_forwarded_state.get(device_id)

            # Always forward the first reading from a device
            if previous is None:
                self.last_forwarded_state[device_id] = copy.deepcopy(data)
                return True

            previous_values = previous.get("values", {})

            # Check online/offline changes
            for field in self.state_fields:
                if data.get(field) != previous.get(field):
                    self.last_forwarded_state[device_id] = copy.deepcopy(data)
                    return True

            # Check numeric values using configured thresholds
            for field, threshold in self.numeric_thresholds.items():
                current_value = values.get(field)
                previous_value = previous_values.get(field)

                if current_value is None or previous_value is None:
                    if current_value != previous_value:
                        self.last_forwarded_state[device_id] = copy.deepcopy(data)
                        return True
                    continue

                if abs(current_value - previous_value) >= threshold:
                    self.last_forwarded_state[device_id] = copy.deepcopy(data)
                    return True

            # Check non-numeric state changes (Govee power, colour, brightness, etc.)
            for field, current_value in values.items():
                if field in self.numeric_thresholds:
                    continue

                previous_value = previous_values.get(field)

                if current_value != previous_value:
                    self.last_forwarded_state[device_id] = copy.deepcopy(data)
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

    def process_sonoff(self, payload):

        thing_list = payload.get("data", {}).get("thingList", [])

        for thing in thing_list:
            item_data = thing.get("itemData", {})

            # Extract device identifier from the incoming MQTT data
            device_id = thing.get("itemData", {}).get("deviceid")

            if not device_id:
                continue

            # Retrieve registered device
            device = self.device_registry.get_device(device_id)

            if not device:
                print(f"[SONOFF] Device {device_id} is not registered.")
                continue

            normalized_data = self.data_normalizer.normalize_sonoff(
                item_data,
                device.device_id,
                device.name
            )

            if self.should_forward(normalized_data):
                self.http_client.post(normalized_data)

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
    # Govee
    # ==========================================

    def register_govee_devices(self):
        """Discover and register Govee devices."""

        devices = self.govee_api_client.get_devices()

        for device_info in devices:

            govee_device = GoveeDevice(
                device_id=device_info.get("device"),
                name=device_info.get("deviceName"),
                sku=device_info.get("sku")
            )

            self.device_registry.register_device(govee_device)

    def poll_govee(self):
        """Periodically retrieve Govee device states."""

        print("[GOVEE] Starting API polling...", flush=True)

        while not self.stop_event.is_set():

            for device in self.device_registry.get_all_devices():

                if not isinstance(device, GoveeDevice):
                    continue

                try:
                    normalized_data = device.get_status()

                    if normalized_data:
                        self.process_telemetry(normalized_data)

                except Exception as error:
                    print(
                        "[GOVEE] Device polling failed:",
                        error,
                        flush=True
                    )

            self.stop_event.wait(3)

    # ==========================================
    # Shutdown
    # ==========================================

    def stop(self):
        """Stop all integrations and release resources."""

        print("\n[HUB] Shutting down...", flush=True)

        self.stop_event.set()

        if self.shelly_thread is not None:
            self.shelly_thread.join(timeout=5)

        if self.govee_thread is not None:
            self.govee_thread.join(timeout=5)

        self.http_client.disconnect()
        self.mqtt_client.disconnect()

        print("[HUB] Home Hub stopped", flush=True)
