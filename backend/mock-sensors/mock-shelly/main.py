from fastapi import FastAPI
from shelly_device import ShellyDevice

app = FastAPI()

# Create simulated Shelly device
device = ShellyDevice()


@app.get("/")
def health():
    return {"status": "Mock Shelly online"}


@app.post("/v2/devices/api/get")
def get_device():
    return {
        "devices": [device.get_status()]
    }