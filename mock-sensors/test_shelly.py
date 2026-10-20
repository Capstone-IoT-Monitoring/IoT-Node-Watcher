import requests
import time

SHELLY_URL = "http://localhost:8001/v2/devices/api/get"
RECEIVER_URL = "http://localhost:30000/sensor"

while True:
    try:
        # Get the latest mock Shelly sensor data
        response = requests.post(
            SHELLY_URL,
            json={
                "ids": ["shelly-mock-001"],
                "select": ["status"]
            },
            timeout=5
        )

        response.raise_for_status()
        sensor_data = response.json()

        # The mock API returns a list of devices
        if not sensor_data:
            print("No device data returned")
            time.sleep(3)
            continue

        device = sensor_data[0]

        # Forward the device data to the EC2 receiver
        result = requests.post(
            RECEIVER_URL,
            json=device,
            timeout=5
        )

        print("Shelly response:", response.status_code)
        print("EC2 response:", result.status_code, result.text)

    except requests.RequestException as error:
        print("Request failed:", error)

    time.sleep(3)