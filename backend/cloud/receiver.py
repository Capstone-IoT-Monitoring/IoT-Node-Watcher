from fastapi import FastAPI, HTTPException
from datetime import datetime, timezone, timedelta
from contextlib import asynccontextmanager
from decimal import Decimal
import boto3

# ==========================================
# DynamoDB Configuration
# ==========================================

dynamodb = boto3.resource(
    "dynamodb",
    region_name="ca-central-1"
)

sensor_table = dynamodb.Table("IoTSensorData")
history_table = dynamodb.Table("IoTHistoricalData")


def convert_floats_to_decimal(data):
    if isinstance(data, float):
        return Decimal(str(data))

    if isinstance(data, dict):
        return {
            key: convert_floats_to_decimal(value)
            for key, value in data.items()
        }

    if isinstance(data, list):
        return [convert_floats_to_decimal(value) for value in data]

    return data

app = FastAPI()

# ==========================================
# API Endpoints
# ==========================================

@app.get("/")
def health():
    return {"status": "online"}


@app.post("/sensor")
def receive_sensor(data: dict):

    data["received_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    print("Received sensor data:", data, flush=True)

    try:
        print("Attempting DynamoDB insert...", flush=True)

        dynamodb_data = convert_floats_to_decimal(data)
        response = sensor_table.put_item(Item=dynamodb_data)

        print(
            "DynamoDB insert successful:",
            response.get("ResponseMetadata", {}).get("HTTPStatusCode"),
            flush=True
        )

    except Exception as e:
        print("DynamoDB INSERT FAILED:", repr(e), flush=True)

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    return {
        "status": "received",
        "device_id": data.get("id")
    }