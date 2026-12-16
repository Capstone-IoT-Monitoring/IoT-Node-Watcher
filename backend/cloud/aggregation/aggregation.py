
"""
Aggregate sensor data into hourly historical readings.
"""

from datetime import datetime, timezone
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


# ==========================================
# Retrieve All Sensor Records
# ==========================================

def get_all_sensor_records():

    records = []

    response = sensor_table.scan()

    records.extend(response.get("Items", []))

    while "LastEvaluatedKey" in response:

        response = sensor_table.scan(
            ExclusiveStartKey=response["LastEvaluatedKey"]
        )

        records.extend(response.get("Items", []))

    return records


# ==========================================
# Hourly Aggregation
# ==========================================

def aggregate_sensor_data():

    now = datetime.now(timezone.utc)

    # Only process completed hours
    current_hour = now.replace(
        minute=0,
        second=0,
        microsecond=0
    )

    print("Starting hourly aggregation...", flush=True)

    records = get_all_sensor_records()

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
            minute=0,
            second=0,
            microsecond=0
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
                    field_stats["sum"] / Decimal(count)
                )

                history_item["reading_count"] = max(
                    history_item["reading_count"],
                    count
                )

        history_table.put_item(Item=history_item)

    # Delete records only after historical writes complete
    with sensor_table.batch_writer() as batch:

        for record in records:

            received_at = datetime.fromisoformat(
                record["received_at"].replace("Z", "+00:00")
            )

            if received_at >= current_hour:
                continue

            hour = received_at.replace(
                minute=0,
                second=0,
                microsecond=0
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