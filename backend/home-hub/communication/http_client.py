
import requests

from communication.device_communication import DeviceCommunication


class HTTPClient(DeviceCommunication):

    def __init__(self):
        self.session = requests.Session()

    def connect(self, connection):
        """HTTP does not require a persistent connection."""
        self.connection = connection

    def get_device_data(self):
        """Retrieve device telemetry from Shelly."""

        response = self.session.post(
            self.connection.endpoint,
            json={
                "ids": [self.connection.device_id],
                "select": ["status"]
            },
            timeout=5
        )

        response.raise_for_status()

        data = response.json()
        return data.get("devices", [])

    def disconnect(self):
        self.session.close()
