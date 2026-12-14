
from abc import ABC, abstractmethod


class Device(ABC):

    def __init__(self, device_id: str, name: str):
        self.device_id = device_id
        self.name = name
        self.online = True

    @abstractmethod
    def get_status(self) -> dict:
        """Return the current device status."""
        pass

    @abstractmethod
    async def simulate(self):
        """Simulate device measurements."""
        pass

    def update_status(self, online: bool):
        """Update device availability."""
        self.online = online

    def get_device_info(self) -> dict:
        return {
            "id": self.device_id,
            "name": self.name,
            "online": self.online
        }
