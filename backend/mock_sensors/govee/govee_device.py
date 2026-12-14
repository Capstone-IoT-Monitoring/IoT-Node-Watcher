from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from mock_sensors.common.device import Device
from communication.govee_api_client import GoveeAPIClient
from normalization.data_normalizer import DataNormalizer

class GoveeDevice(Device):

    def __init__(self, device_id: str, name: str, sku: str):
        super().__init__(device_id, name)

        self.sku = sku

        self.api_client = GoveeAPIClient()
        self.data_normalizer = DataNormalizer()

        self.current_status = None

    def get_status(self) -> dict | None:
        """Retrieve and normalize the current Govee device state."""

        response = self.api_client.get_device_state(
            self.device_id,
            self.sku
        )

        if not response:
            self.update_status(False)
            return None

        normalized_data = self.data_normalizer.normalize_govee(
            response,
            self.name
        )

        self.update_status(normalized_data["online"])

        self.current_status = normalized_data

        return normalized_data

    async def simulate(self):
        """Govee retrieves real measurements through its cloud API."""
        pass
