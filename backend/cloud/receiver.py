from fastapi import FastAPI, HTTPException
from datetime import datetime, timezone, timedelta
from contextlib import asynccontextmanager
from decimal import Decimal
import asyncio
import boto3
from botocore.exceptions import ClientError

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


# ==========================================
# Hourly Aggregation
# ==========================================

def aggregate_sensor_data():

    now = datetime.now(timezone.utc)

    # Only process completed hours
    current_hour = now.replace(
        minute=0, second=0, microsecond=0
    )

    print("Starting hourly aggregation...", flush=True)

    # Retrieve sensor records
    response = sensor_table.scan()
    records = response["Items"]

    while "LastEvaluatedKey" in response:
        response = sensor_table.scan(
            ExclusiveStartKey=response["LastEvaluatedKey"]
        )
        records.extend(response["Items"])

    # Group readings by device and hour
    aggregated = {}

    for record in records:

        received_at = datetime.fromisoformat(
            record["received_at"].replace("Z", "+00:00")
        )

        # Don't process current-hour readings
        if received_at >= current_hour:
            continue

        hour = received_at.replace(
            minute=0, second=0, microsecond=0
        ).isoformat()

        device_id = record["id"]
        key = (device_id, hour)

        if key not in aggregated:
            aggregated[key] = {
                "name": record.get("name"),
                "values": {}
            }

        values = record.get("values", {})

        # Aggregate every numeric field
        for field, value in values.items():

            if value is None or isinstance(value, bool):
                continue

            if not isinstance(value, (int, float, Decimal)):
                continue

            if field not in aggregated[key]["values"]:
                aggregated[key]["values"][field] = {
                    "sum": Decimal("0"),
                    "count": 0
                }

            aggregated[key]["values"][field]["sum"] += Decimal(
                str(value)
            )

            aggregated[key]["values"][field]["count"] += 1

    # Save historical averages
    for (device_id, hour), stats in aggregated.items():

        history_item = {
            "device_id": device_id,
            "hour": hour,
            "reading_count": 0,
            "values": {}
        }

        if stats["name"] is not None:
            history_item["name"] = stats["name"]

        for field, field_stats in stats["values"].items():

            count = field_stats["count"]

            if count > 0:
                history_item["values"][f"avg_{field}"] = (
                    field_stats["sum"] / count
                )

                history_item["reading_count"] = max(
                    history_item["reading_count"],
                    count
                )

        history_table.put_item(Item=history_item)

    # Delete only records belonging to successfully aggregated groups
    with sensor_table.batch_writer() as batch:
        for record in records:

            received_at = datetime.fromisoformat(
                record["received_at"].replace("Z", "+00:00")
            )

            if received_at >= current_hour:
                continue

            hour = received_at.replace(
                minute=0, second=0, microsecond=0
            ).isoformat()

            key = (record["id"], hour)

            if key in aggregated:
                batch.delete_item(
                    Key={
                        "id": record["id"],
                        "received_at": record["received_at"]
                    }
                )

    print(
        f"Hourly aggregation completed. "
        f"Processed {len(aggregated)} device-hour groups.",
        flush=True
    )


# ==========================================
# Hourly Background Task
# ==========================================

async def hourly_aggregation_loop():

    while True:

        now = datetime.now(timezone.utc)

        next_hour = (
            now.replace(minute=0, second=0, microsecond=0)
            + timedelta(hours=1)
        )

        seconds_until_next_hour = (
            next_hour - now
        ).total_seconds()

        await asyncio.sleep(seconds_until_next_hour)

        try:
            await asyncio.to_thread(aggregate_sensor_data)

        except Exception as e:
            print(
                f"Hourly aggregation error: {e}",
                flush=True
            )


# ==========================================
# FastAPI Lifecycle
# ==========================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    task = asyncio.create_task(hourly_aggregation_loop())

    yield

    task.cancel()

    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(lifespan=lifespan)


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