
import os
import requests

from dotenv import load_dotenv

load_dotenv()


class GoveeAPIClient:

    BASE_URL = "https://openapi.api.govee.com"

    def __init__(self):
        self.api_key = os.getenv("GOVEE_API_KEY")

        if not self.api_key:
            raise ValueError("[GOVEE] API key not found.")

        self.headers = {
            "Govee-API-Key": self.api_key,
            "Content-Type": "application/json"
        }

    def get_devices(self):
        """Retrieve all supported devices registered to the Govee account."""

        url = f"{self.BASE_URL}/router/api/v1/user/devices"

        try:
            response = requests.get(
                url,
                headers=self.headers,
                timeout=15
            )

            response.raise_for_status()

            data = response.json()

            if data.get("code") != 200:
                print("[GOVEE] Device discovery failed:", data)
                return []

            return data.get("data", [])

        except requests.exceptions.RequestException as e:
            print("[GOVEE] Device discovery error:", e)
            return []

    def get_device_state(self, device_id, sku):
        """Retrieve the current state of a specific Govee device."""

        url = f"{self.BASE_URL}/router/api/v1/device/state"

        payload = {
            "requestId": "govee-state-request",
            "payload": {
                "sku": sku,
                "device": device_id
            }
        }

        try:
            response = requests.post(
                url,
                headers=self.headers,
                json=payload,
                timeout=15
            )

            response.raise_for_status()

            data = response.json()

            if data.get("code") != 200:
                print("[GOVEE] State retrieval failed:", data)
                return None

            return data

        except requests.exceptions.RequestException as e:
            print("[GOVEE] State retrieval error:", e)
            return None
