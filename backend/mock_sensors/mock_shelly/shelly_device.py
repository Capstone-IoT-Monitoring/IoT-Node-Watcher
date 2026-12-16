
import asyncio
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.device import Device

class ShellyDevice(Device):

    def __init__(self):
        super().__init__(
            device_id="shelly-mock-001",
            name="Test Smart Plug"
        )

        self.device_type = "switch"

        self.switch_state = False
        self.power = 0.0
        self.voltage = 120.0
        self.current = 0.0
        self.temperature = 24.0

    def get_status(self) -> dict:
        return {
            "switch:0": {
                "output": self.switch_state,
                "apower": self.power,
                "voltage": self.voltage,
                "current": self.current
            },
            "temperature:0": {
                "tC": self.temperature
            }
        }

    def set_switch(self, state: bool):
        self.switch_state = state

    async def simulate(self):
        """Continuously simulate Shelly measurements."""

        while True:

            # Simulate voltage fluctuations
            self.voltage = round(
                max(115, min(125,
                    self.voltage + random.uniform(-0.2, 0.2)
                )),
                2
            )

            # Simulate power consumption
            if self.switch_state:
                self.power = round(random.uniform(35, 90), 2)
            else:
                self.power = 0.0

            # Calculate current
            self.current = round(
                self.power / self.voltage, 3
            )

            # Simulate temperature
            self.temperature = round(
                max(18, min(40,
                    self.temperature + random.uniform(-0.5, 0.5)
                )),
                2
            )

            # Simulate availability
            self.online = random.random() > 0.02

            await asyncio.sleep(2)
