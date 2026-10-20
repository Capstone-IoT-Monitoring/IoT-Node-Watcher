from fastapi import FastAPI
from datetime import datetime, timezone

app = FastAPI()

@app.get("/")
def health():
    return {"status": "online"}

@app.post("/sensor")
def receive_sensor(data: dict):
    data["received_at"] = datetime.now(timezone.utc).isoformat()
    print("Received sensor data:", data, flush=True)

    return {
        "status": "received",
        "device_id": data.get("device_id")
    }