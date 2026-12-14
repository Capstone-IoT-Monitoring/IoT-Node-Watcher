
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from shelly_device import ShellyDevice


device = ShellyDevice()


@asynccontextmanager
async def lifespan(app: FastAPI):
    simulation_task = asyncio.create_task(device.simulate())

    yield

    simulation_task.cancel()

    try:
        await simulation_task
    except asyncio.CancelledError:
        pass


app = FastAPI(lifespan=lifespan)


@app.get("/")
def health():
    return {"status": "Mock Shelly online"}


@app.post("/v2/devices/api/get")
def get_device():
    return {"devices": [device.get_status()]}
