#!/bin/bash

dnf update -y
dnf install python3-pip -y

mkdir -p /app

pip3 install fastapi uvicorn

cat > /app/receiver.py <<'PY'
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
        "device_id": data.get("id")
    }
PY

cat > /etc/systemd/system/receiver.service <<'SERVICE'
[Unit]
Description=IoT Cloud Sensor Receiver
After=network.target

[Service]
WorkingDirectory=/app
ExecStart=/usr/local/bin/uvicorn receiver:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
SERVICE

systemctl daemon-reload
systemctl enable receiver
systemctl start receiver