from pathlib import Path
import sys
import json

sys.path.append(
    str(Path(__file__).resolve().parent.parent.parent)
)

from home_hub import GoveeAPIClient

from normalization.data_normalizer import DataNormalizer


if __name__ == "__main__":

    api_client = GoveeAPIClient()
    normalizer = DataNormalizer()

    devices = api_client.get_devices()

    print(f"[GOVEE] Found {len(devices)} devices.")

    for device in devices:

        state = api_client.get_device_state(
            device.get("device"),
            device.get("sku")
        )

        if state:
            normalized = normalizer.normalize_govee(
                state,
                device.get("deviceName")
            )

            print("[GOVEE] Normalized Data:")
            print(json.dumps(normalized, indent=4))
