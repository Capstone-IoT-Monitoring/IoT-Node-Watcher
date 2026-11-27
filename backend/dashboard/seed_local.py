"""Fake data for testing before Wasiq's table exists. Matches the assumed schema in api.py."""
import random
from decimal import Decimal
from datetime import datetime, timedelta, timezone
import boto3

ENDPOINT = "http://localhost:4566"
db = boto3.resource("dynamodb", region_name="us-east-1", endpoint_url=ENDPOINT,
                    aws_access_key_id="test", aws_secret_access_key="test")
try:
    db.create_table(TableName="readings",
        KeySchema=[{"AttributeName": "device_id", "KeyType": "HASH"},
                   {"AttributeName": "timestamp", "KeyType": "RANGE"}],
        AttributeDefinitions=[{"AttributeName": "device_id", "AttributeType": "S"},
                              {"AttributeName": "timestamp", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST")
except Exception as e:
    print("create_table:", e)

t, now = db.Table("readings"), datetime.now(timezone.utc)
for dev in ["living-room", "garage"]:
    with t.batch_writer() as w:
        for h in range(24 * 10):
            ts = (now - timedelta(hours=h)).isoformat()
            w.put_item(Item={"device_id": dev, "timestamp": ts,
                             "temperature": Decimal(str(round(random.uniform(14, 24), 1))),
                             "humidity": random.randint(40, 55),
                             "battery": max(5, 90 - h // 10)})
print("seeded")
