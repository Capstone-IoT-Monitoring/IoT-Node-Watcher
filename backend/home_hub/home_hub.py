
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

import json


class HomeHub:

    def __init__(self):

        self.receiver_url = os.getenv(
            "RECEIVER_URL",
            "http://35.183.22.46:8000/sensor"
        )

        # Device registry
        self.device_registry = DeviceRegistry()

        self.http_client = HTTPClient()
        self.mqtt_client = MQTTClient(
            message_handler=self.process_sonoff
        )

        self.govee_api_client = GoveeAPIClient()
        self.data_normalizer = DataNormalizer()

        self.stop_event = threading.Event()

        self.http_threads = []
        self.govee_thread = None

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
            "brightness_pct": 1.0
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

    def load_devices(self):

        with open("devices.json", "r") as file:
            config = json.load(file)

        for item in config["devices"]:

            connection = DeviceConnection(
                device_id=item["id"],
                name=item["name"],
                vendor=item["vendor"],
                protocol=item["protocol"],
                endpoint=item.get("endpoint"),
                broker=item.get("broker"),
                port=item.get("port", 1883),
                telemetry_topic=item.get("telemetry_topic"),
                command_topic=item.get("command_topic"),
                sku=item.get("sku")
            )

            self.device_registry.register(connection)

            print(
                f"[HUB] Registered {connection.name} "
                f"({connection.vendor})"
            )

    
    def start_device_connections(self):

        mqtt_started = False
        govee_devices_found = False

        for device in self.device_registry.get_all_devices():

            # HTTP devices
            if device.protocol == "http":

                print(f"[HUB] Starting HTTP polling for {device.name}")

                self.http_client.connect(device)

                thread = threading.Thread(
                    target=self.poll_http,
                    args=(device,),
                    daemon=True
                )

                self.http_threads.append(thread)
                thread.start()

            # MQTT devices
            elif device.protocol == "mqtt":

                print(f"[HUB] Registering MQTT device: {device.name}")

                if not mqtt_started:
                    self.mqtt_client.connect(device)
                    mqtt_started = True

            # Vendor API devices
            elif device.protocol == "api":

                if device.vendor == "govee":
                    print(f"[HUB] Registering Govee device: {device.name}")

                    govee_device = GoveeDevice(
                        device_id=device.device_id,
                        name=device.name,
                        sku=device.sku
                    )

                    self.device_registry.register(govee_device)
                    govee_devices_found = True

                else:
                    print(f"[HUB] Unsupported API vendor: {device.vendor}")

        # Start Govee polling if Govee devices exist
        if govee_devices_found:

            self.govee_thread = threading.Thread(
                target=self.poll_govee,
                daemon=True
            )

            self.govee_thread.start()


    def start(self):

        print("\n================================")
        print("HOME HUB")
        print("================================")

        self.load_devices()

        self.start_device_connections()

        print("[HUB] Home Hub started")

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
    # HTTP integration
    # ==========================================

    def poll_http(self, device):

        print(f"[HTTP] Starting polling for {device.name}")

        while not self.stop_event.is_set():

            try:
                sensor_data = self.http_client.get_device_data(device)

                if not sensor_data:
                    print(f"[HTTP] No data returned for {device.name}")

                else:
                    for device_data in sensor_data:

                        if device.vendor == "shelly":

                            normalized_data = (
                                self.data_normalizer.normalize_shelly(
                                    device_data,
                                    device.device_id,
                                    device.name
                                )
                            )

                            self.process_telemetry(normalized_data)

                        else:
                            print(
                                f"[HTTP] No normalizer configured for "
                                f"{device.vendor}"
                            )

            except requests.RequestException as error:
                print(f"[HTTP] Request failed for {device.name}: {error}")

            except (KeyError, ValueError, TypeError) as error:
                print(f"[HTTP] Invalid payload for {device.name}: {error}")

            self.stop_event.wait(3)


    # ==========================================
    # Sonoff MQTT integration
    # ==========================================

    def process_sonoff(self, payload, topic):
        """Process incoming Sonoff MQTT telemetry."""

        thing_list = payload.get("data", {}).get("thingList", [])

        if not thing_list:
            print("[SONOFF] No devices found in payload.", flush=True)
            return

        # Expected topic: iot/sensors/{device_id}/telemetry
        topic_parts = topic.split("/")

        if len(topic_parts) < 4:
            print(f"[SONOFF] Invalid MQTT topic: {topic}", flush=True)
            return

        device_id = topic_parts[2]

        device = self.device_registry.get_device(device_id)

        if not device:
            print(
                f"[SONOFF] Device {device_id} is not registered.",
                flush=True
            )
            return

        for thing in thing_list:

            item_data = thing.get("itemData", {})

            print(
                f"[SONOFF] Processing device: {device.name} ({device_id})",
                flush=True
            )

            normalized_data = self.data_normalizer.normalize_sonoff(
                item_data,
                device.device_id,
                device.name
            )

            print(
                f"[SONOFF] Normalized telemetry: {normalized_data}",
                flush=True
            )

            self.process_telemetry(normalized_data)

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

    def poll_govee(self):
        """Periodically retrieve Govee device states."""

        print("[GOVEE] Starting API polling...", flush=True)

        while not self.stop_event.is_set():

            govee_devices = [
                device
                for device in self.device_registry.get_all_devices()
                if isinstance(device, GoveeDevice)
            ]

            if not govee_devices:
                print("[GOVEE] No registered Govee devices found.", flush=True)

            for device in govee_devices:

                try:
                    print(
                        f"[GOVEE] Polling device: {device.name} "
                        f"({device.device_id})",
                        flush=True
                    )

                    normalized_data = device.get_status()

                    if normalized_data:
                        print(
                            f"[GOVEE] Received telemetry: {normalized_data}",
                            flush=True
                        )

                        self.process_telemetry(normalized_data)

                    else:
                        print(
                            f"[GOVEE] No telemetry returned for {device.name}.",
                            flush=True
                        )

                except Exception as error:
                    print(
                        f"[GOVEE] Device polling failed for "
                        f"{device.name} ({device.device_id}): {error}",
                        flush=True
                    )

            self.stop_event.wait(3)

    # ==========================================
    # Shutdown
    # ==========================================

    def stop(self):
        """Stop all integrations and release resources."""

        print("\n[HUB] Shutting down...", flush=True)

        # Signal all polling threads to stop
        self.stop_event.set()

        # Stop all HTTP polling threads
        for thread in self.http_threads:
            if thread.is_alive():
                thread.join(timeout=5)

        # Stop Govee polling thread
        if self.govee_thread is not None:
            if self.govee_thread.is_alive():
                self.govee_thread.join(timeout=5)

        # Disconnect communication clients
        self.http_client.disconnect()
        self.mqtt_client.disconnect()

        print("[HUB] Home Hub stopped", flush=True)
