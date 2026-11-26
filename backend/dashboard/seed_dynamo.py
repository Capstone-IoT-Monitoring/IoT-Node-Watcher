"""
Create + fill the dashboard tables so you can test the REAL DynamoDB path.

  Your own AWS account (temp keys already set in this terminal):
      $env:USE_AWS="1"
      python seed_dynamo.py
  Local Floci instead:
      python seed_dynamo.py

Creates (skips if they already exist):
  Alerts   key: id (S)                       -> mirrors Wasiq's table
  readings key: device_id (S) + timestamp (S) -> what the Trends/cards read
Costs ~nothing (on-demand billing). Delete both tables in the console when done.
"""
import os
import random
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3

USE_AWS = os.getenv("USE_AWS") == "1"
REGION = os.getenv("AWS_REGION", "ca-central-1")
ALERTS_TABLE = os.getenv("ALERTS_TABLE", "Alerts")
READINGS_TABLE = os.getenv("READINGS_TABLE", "readings")

kw = {"region_name": REGION}
if not USE_AWS:
    kw.update(endpoint_url=os.getenv("DYNAMODB_ENDPOINT", "http://localhost:4566"),
              aws_access_key_id="test", aws_secret_access_key="test")
db = boto3.resource("dynamodb", **kw)
print("Target:", "REAL AWS" if USE_AWS else "local Floci", "| region", REGION)


def ensure(name, keys, attrs):
    try:
        t = db.create_table(TableName=name, KeySchema=keys, AttributeDefinitions=attrs,
                            BillingMode="PAY_PER_REQUEST")
        t.wait_until_exists()
        print("created", name)
    except db.meta.client.exceptions.ResourceInUseException:
        print(name, "already exists")
    return db.Table(name)


alerts = ensure(ALERTS_TABLE,
                [{"AttributeName": "id", "KeyType": "HASH"}],
                [{"AttributeName": "id", "AttributeType": "S"}])
readings = ensure(READINGS_TABLE,
                  [{"AttributeName": "device_id", "KeyType": "HASH"},
                   {"AttributeName": "timestamp", "KeyType": "RANGE"}],
                  [{"AttributeName": "device_id", "AttributeType": "S"},
                   {"AttributeName": "timestamp", "AttributeType": "S"}])

now = datetime.now(timezone.utc)

for rule, title, sev, val, msg, mins in [
        ("r1", "High Temperature", "CRITICAL", 35.0, "temperature value 35.0 is above threshold 30.0", 5),
        ("r2", "Low Temperature", "WARNING", 2.0, "temperature value 2.0 is below threshold 5.0", 60)]:
    alerts.put_item(Item={"id": str(uuid.uuid4()), "device_id": "temp-01", "rule_id": rule, "title": title,
                          "severity": sev, "status": "ACTIVE", "value": Decimal(str(val)), "message": msg,
                          "raised_at": (now - timedelta(minutes=mins)).isoformat()})
print("seeded alerts")

# patio gets older readings so it shows Offline
with readings.batch_writer() as w:
    for dev, off in {"living-room": 0, "garage": 0, "patio": 5}.items():
        for h in range(24 * 10):
            w.put_item(Item={"device_id": dev,
                             "timestamp": (now - timedelta(hours=h + off)).isoformat(),
                             "temperature": Decimal(str(round(random.uniform(14, 24), 1))),
                             "humidity": random.randint(40, 55),
                             "battery": max(5, 90 - h // 10)})
print("seeded readings")
