# mock shelly sensor

import asyncio
import random
import time

from contextlib import asynccontextmanager
from fastapi import FastAPI
from pydantic import BaseModel


device = {
    "id": "shelly-mock-001",
    "type": "switch",
    "online": True,
    "name": "Test Smart Plug",
    "status": {
        "switch:0": {
            "output": False,
            "apower": 0.0,
            "voltage": 120.0,
            "current": 0.0
        },
        "temperature:0": {
            "tC": 24.0
        }
    }
}

running = True


async def simulate_device():
    """Continuously update simulated device measurements."""
    global running

    while running:
        switch = device["status"]["switch:0"]
        temperature = device["status"]["temperature:0"]

        # Simulate small voltage fluctuations
        switch["voltage"] = round(
            max(115, min(125, switch["voltage"] +
                         random.uniform(-0.8, 0.8))),
            2
        )

        # Power consumption depends on switch state
        if switch["output"]:
            switch["apower"] = round(
                random.uniform(35, 90), 2
            )
        else:
            switch["apower"] = 0.0

        # Estimate current from power and voltage
        switch["current"] = round(
            switch["apower"] / switch["voltage"], 3
        )

        # Temperature changes gradually, with slight random drift
        temperature["tC"] = round(
            max(18, min(40,
                temperature["tC"] +
                random.uniform(-0.15, 0.2)
            )),
            2
        )

        # Occasionally simulate the device going offline
        device["online"] = random.random() > 0.02

        await asyncio.sleep(2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(simulate_device())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="Mock Shelly API",
    lifespan=lifespan
)


class DeviceQuery(BaseModel):
    ids: list[str]
    select: list[str] = ["status"]


class SwitchCommand(BaseModel):
    id: str
    channel: int = 0
    on: bool


@app.get("/")
def home():
    return {
        "message": "Mock Shelly API is running",
        "device_id": device["id"]
    }


@app.post("/v2/devices/api/get")
def get_device(query: DeviceQuery):
    if device["id"] not in query.ids:
        return {"error": "Device not found"}

    return [{
        "id": device["id"],
        "type": device["type"],
        "online": 1 if device["online"] else 0,
        "name": device["name"],
        "status": device["status"]
    }]


@app.post("/v2/devices/api/set/switch")
def set_switch(command: SwitchCommand):
    if command.id != device["id"]:
        return {"error": "Device not found"}

    if command.channel != 0:
        return {"error": "Channel not found"}

    device["status"]["switch:0"]["output"] = command.on

    return {
        "isok": True,
        "device_id": device["id"],
        "output": command.on
    }