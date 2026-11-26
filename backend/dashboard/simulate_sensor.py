
import argparse
import os
import random
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import boto3

ap = argparse.ArgumentParser()
ap.add_argument("--devices", nargs="+", default=["living-room", "garage"])
ap.add_argument("--interval", type=float, default=5, help="seconds between readings")
ap.add_argument("--alert-every", type=int, default=0, help="every Nth reading spikes >30 C and raises an alert (0 = never)")
args = ap.parse_args()

USE_AWS = os.getenv("USE_AWS") == "1"
kw = {"region_name": os.getenv("AWS_REGION", "ca-central-1")}
if not USE_AWS:
    kw.update(endpoint_url=os.getenv("DYNAMODB_ENDPOINT", "http://localhost:4566"),
              aws_access_key_id="test", aws_secret_access_key="test")
db = boto3.resource("dynamodb", **kw)
readings = db.Table(os.getenv("READINGS_TABLE", "readings"))
alerts = db.Table(os.getenv("ALERTS_TABLE", "Alerts"))

state = {d: {"t": random.uniform(18, 22), "h": random.randint(42, 52), "b": 90.0} for d in args.devices}
print("Simulating", args.devices, "every", args.interval, "s on", "REAL AWS" if USE_AWS else "local Floci", "- Ctrl+C to stop")

n = 0
try:
    while True:
        n += 1
        now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        for d, s in state.items():
            spike = args.alert_every and n % args.alert_every == 0 and d == args.devices[0]
            s["t"] = random.uniform(30.5, 33) if spike else min(max(s["t"] + random.uniform(-0.6, 0.6), 15), 26)
            s["h"] = min(max(s["h"] + random.randint(-1, 1), 35), 60)
            s["b"] = max(5.0, s["b"] - 0.02)
            temp = round(s["t"], 1)
            readings.put_item(Item={"device_id": d, "timestamp": now, "temperature": Decimal(str(temp)),
                                    "humidity": s["h"], "battery": int(s["b"])})
            print(f"{now[11:19]}  {d:12} {temp} C  {s['h']} %  {int(s['b'])} %" + ("  << ALERT" if spike else ""))
            if spike:
                alerts.put_item(Item={"id": str(uuid.uuid4()), "device_id": d, "rule_id": "r1",
                                      "title": "High Temperature", "severity": "CRITICAL", "status": "ACTIVE",
                                      "value": Decimal(str(temp)),
                                      "message": f"temperature value {temp} is above threshold 30.0",
                                      "raised_at": now})
        time.sleep(args.interval)
except KeyboardInterrupt:
    print("stopped")
