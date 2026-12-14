
import requests
import threading

from communication.device_communication import DeviceCommunication


class HTTPClient(DeviceCommunication):

    def __init__(self):
        self.session = requests.Session()
        self.lock = threading.Lock()

    def connect(self, connection):
        """Validate an HTTP device connection."""

        if not connection.endpoint:
            raise ValueError(
                f"Missing HTTP endpoint for {connection.device_id}"
            )

    def get_device_data(self, connection):
        """Retrieve telemetry for a specific HTTP device."""

        with self.lock:
            response = self.session.post(
                connection.endpoint,
                json={
                    "ids": [connection.device_id],
                    "select": ["status"]
                },
                timeout=5
            )

        response.raise_for_status()

        data = response.json()
        return data.get("devices", [])

    def disconnect(self):
        """Close the HTTP session."""

        self.session.close()
