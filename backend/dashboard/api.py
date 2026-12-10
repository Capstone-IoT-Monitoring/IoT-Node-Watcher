import os
import random
from typing import Optional
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

# ---------- CONFIG (edit these) ----------
TABLE_NAME = os.getenv("READINGS_TABLE", "readings")
ALERTS_TABLE = os.getenv("ALERTS_TABLE", "Alerts")
REGION = os.getenv("AWS_REGION", "ca-central-1")
USE_AWS = os.getenv("USE_AWS") == "1"   # USE_AWS=1 -> real AWS using your own credentials
# Floci (local emulator) by default; real AWS when USE_AWS=1
ENDPOINT = "" if USE_AWS else os.getenv("DYNAMODB_ENDPOINT", "http://localhost:4566")
PK = os.getenv("READINGS_PK", "device_id")     # partition key
SK = os.getenv("READINGS_SK", "timestamp")     # sort key, ISO-8601 string e.g. 2026-11-26T10:42:00+00:00
# Ethan's IoTHistoricalData: READINGS_TABLE=IoTHistoricalData READINGS_SK=hour (hourly averages in a "values" map)
OFFLINE_AFTER = timedelta(hours=2)   # readings are hourly, so 2h of silence = Offline
# Cross-account access: ARN of a read-only role in the account that owns the table (e.g. Wasiq's).
ALERTS_ROLE_ARN = os.getenv("ALERTS_ROLE_ARN")       # role to read the Alerts table
READINGS_ROLE_ARN = os.getenv("READINGS_ROLE_ARN")   # optional: role to read the readings table
MOCK = os.getenv("MOCK") == "1"   # MOCK=1 -> fake in-memory data, no DynamoDB/Docker needed
MOCK_READINGS = MOCK or os.getenv("MOCK_READINGS") == "1"   # fake readings only
MOCK_ALERTS = MOCK or os.getenv("MOCK_ALERTS") == "1"       # fake alerts only
# -----------------------------------------

kwargs = {"region_name": REGION}
if ENDPOINT:
    kwargs.update(endpoint_url=ENDPOINT, aws_access_key_id="test", aws_secret_access_key="test")

_dbs = {}   # cache: role arn (or None) -> (dynamodb resource, expiry)


def get_db(role_arn=None):
    """DynamoDB resource using your own credentials, or temporary ones from assuming a role in another account."""
    now = datetime.now(timezone.utc)
    cached = _dbs.get(role_arn)
    if cached and (cached[1] is None or cached[1] - now > timedelta(minutes=5)):
        return cached[0]
    if not role_arn:
        db, exp = boto3.resource("dynamodb", **kwargs), None
    else:
        c = boto3.client("sts", region_name=REGION).assume_role(
            RoleArn=role_arn, RoleSessionName="dashboard-api", DurationSeconds=3600)["Credentials"]
        db = boto3.resource("dynamodb", region_name=REGION, aws_access_key_id=c["AccessKeyId"],
                            aws_secret_access_key=c["SecretAccessKey"], aws_session_token=c["SessionToken"])
        exp = c["Expiration"]
    _dbs[role_arn] = (db, exp)
    return db


def readings_table():
    return get_db(READINGS_ROLE_ARN).Table(TABLE_NAME)


if MOCK_READINGS:
    _now = datetime.now(timezone.utc)
    MOCK_DATA = {
        dev: [{PK: dev, SK: (_now - timedelta(hours=h + off)).isoformat(),
               "temperature": round(random.uniform(14, 24), 1),
               "humidity": random.randint(40, 55),
               "battery": max(5, 90 - h // 10)} for h in range(24 * 10)]
        for dev, off in {"living-room": 0, "garage": 0, "patio": 5}.items()   # patio = offline
    }

app = FastAPI(title="Dashboard API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def clean(item: dict) -> dict:
    """DynamoDB returns Decimal; JSON needs float. Also maps Ethan's hourly-aggregate shape
    (hour + values.avg_temperature_c / avg_humidity_pct) to the fields the dashboard expects."""
    out = {k: float(v) if isinstance(v, Decimal) else v for k, v in item.items() if k != "values"}
    vals = item.get("values")
    if isinstance(vals, dict):
        t, h = vals.get("avg_temperature_c"), vals.get("avg_humidity_pct")
        out["temperature"] = round(float(t), 2) if t is not None else None
        out["humidity"] = round(float(h), 2) if h is not None else None
        out["timestamp"] = out.get("hour") or out.get(SK)
    return out


def parse(ts: str) -> datetime:
    d = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def latest_for(device_id: str):
    if MOCK_READINGS:
        return MOCK_DATA[device_id][0] if device_id in MOCK_DATA else None
    r = readings_table().query(KeyConditionExpression=Key(PK).eq(device_id),
                    ScanIndexForward=False, Limit=1)
    return clean(r["Items"][0]) if r["Items"] else None


def device_ids():
    if MOCK_READINGS:
        return sorted(MOCK_DATA)
    # Scan is fine for a handful of devices. If Wasiq makes a devices table, read that instead.
    ids, kw = set(), {"ProjectionExpression": PK}
    while True:
        r = readings_table().scan(**kw)
        ids.update(i[PK] for i in r["Items"])
        if "LastEvaluatedKey" not in r:
            return sorted(ids)
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]


@app.get("/devices")
def devices():
    """Latest reading per device -> drives the Home Dashboard cards."""
    out = []
    for did in device_ids():
        latest = latest_for(did)
        status = "new"
        if latest:
            age = datetime.now(timezone.utc) - parse(latest[SK])
            status = "offline" if age > OFFLINE_AFTER else "online"
        out.append({"device_id": did, "status": status, "latest": latest})
    return out


@app.get("/devices/{device_id}/readings")
def readings(device_id: str, period: str = "7d", start: Optional[str] = None, end: Optional[str] = None):
    """Readings in a period -> drives the Trends page. period: today | 7d | 30d | custom"""
    now = datetime.now(timezone.utc)
    if period == "today":
        lo, hi = now.replace(hour=0, minute=0, second=0, microsecond=0), now
    elif period == "7d":
        lo, hi = now - timedelta(days=7), now
    elif period == "30d":
        lo, hi = now - timedelta(days=30), now
    elif period == "custom" and start and end:
        lo = datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
        hi = datetime.fromisoformat(end).replace(tzinfo=timezone.utc) + timedelta(days=1)
        if hi <= lo:
            raise HTTPException(400, "End date must be on or after start date")
    else:
        raise HTTPException(400, "Bad period")

    if MOCK_READINGS:
        items = [i for i in MOCK_DATA.get(device_id, []) if lo.isoformat() <= i[SK] <= hi.isoformat()]
        return {"device_id": device_id, "period": period, "readings": sorted(items, key=lambda i: i[SK])}
    items, kw = [], dict(
        KeyConditionExpression=Key(PK).eq(device_id) & Key(SK).between(lo.isoformat(), hi.isoformat()))
    while True:
        r = readings_table().query(**kw)
        items += [clean(i) for i in r["Items"]]
        if "LastEvaluatedKey" not in r:
            break
        kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    return {"device_id": device_id, "period": period, "readings": items}


# ---------------- Alerts (Wasiq's "Alerts" table) ----------------
# Fields seen in the AWS console: id (key), device_id, message, raised_at, rule_id
if MOCK_ALERTS:
    _n = datetime.now(timezone.utc)
    MOCK_ALERT_ITEMS = [
        {"id": "mock-1", "device_id": "temp-01", "rule_id": "r1", "raised_at": (_n - timedelta(minutes=5)).isoformat(),
         "message": "temperature above 30 C (31.2)"},
        {"id": "mock-2", "device_id": "temp-01", "rule_id": "r2", "raised_at": (_n - timedelta(hours=1)).isoformat(),
         "message": "temperature below 10 C (8.7)"},
        {"id": "mock-3", "device_id": "garage", "rule_id": "r1", "raised_at": (_n - timedelta(days=1)).isoformat(),
         "message": "temperature above 30 C (33.0)"},
    ]

def alerts_table():
    return get_db(ALERTS_ROLE_ARN).Table(ALERTS_TABLE)


@app.get("/alerts")
def alerts(limit: int = 20, device_id: Optional[str] = None):
    """Newest alerts first -> drives the Recent Alerts panel."""
    if MOCK_ALERTS:
        items = [dict(i) for i in MOCK_ALERT_ITEMS]
    else:
        items, kw = [], {}
        try:
            while True:
                r = alerts_table().scan(**kw)      # fine for a small table; use a GSI if it grows
                items += [clean(i) for i in r["Items"]]
                if "LastEvaluatedKey" not in r:
                    break
                kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]
        except (BotoCoreError, ClientError) as e:
            # surfaces credential / permission / wrong-table problems in the browser and terminal
            raise HTTPException(502, f"Could not read table '{ALERTS_TABLE}': {e}")
    if device_id:
        items = [i for i in items if i.get("device_id") == device_id]
    items.sort(key=lambda i: str(i.get("raised_at", "")), reverse=True)
    return items[: max(1, min(limit, 100))]
