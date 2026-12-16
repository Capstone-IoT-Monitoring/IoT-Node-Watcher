
import asyncio
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.device import Device

class SonoffDevice(Device):

    def __init__(self):
        super().__init__(
            device_id="10018a2b3c",
            name="Sonoff THR316"
        )

        self.device_type = "THR316"
        self.switch_state = False
        self.temperature = 24.0
        self.humidity = 55.0

    def get_status(self) -> dict:
        return {
            "switch": "on" if self.switch_state else "off",
            "currentTemperature": str(self.temperature),
            "currentHumidity": str(self.humidity),
            "tempUnit": 0,
            "sensorType": "THS01",
            "autoControlEnabled": 0
        }

    def set_switch(self, state: bool):
        self.switch_state = state

    async def simulate(self):
        """Continuously simulate Sonoff environmental measurements."""

        while True:

            self.temperature = round(
                max(18.0, min(40.0,
                    self.temperature + random.uniform(-0.5, 0.5)
                )),
                2
            )

            self.humidity = round(
                max(25.0, min(85.0,
                    self.humidity + random.uniform(-1, 1)
                )),
                2
            )

            await asyncio.sleep(2)
