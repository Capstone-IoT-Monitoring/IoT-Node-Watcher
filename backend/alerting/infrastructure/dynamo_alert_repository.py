import os
from datetime import datetime
from decimal import Decimal
from typing import Optional

import boto3
from boto3.dynamodb.conditions import Attr

from domain.entities import Alert, AlertSeverity, AlertStatus
from domain.repositories import IAlertRepository


class DynamoAlertRepository(IAlertRepository):
    def __init__(self, table_name: Optional[str] = None):
        table_name = table_name or os.getenv("ALERTS_TABLE", "Alerts")
        dynamodb = boto3.resource(
            "dynamodb",
            region_name=os.getenv("AWS_REGION", "ca-central-1"),  # Canada (Central)
            endpoint_url=os.getenv("DYNAMODB_ENDPOINT") or None,  # set only for Floci/local
        )
        self._table = dynamodb.Table(table_name)

    # UML message 8: save
    def save(self, alert: Alert) -> None:
        self._table.put_item(Item={
            "id": alert.id,
            "rule_id": alert.rule_id,
            "device_id": alert.device_id,
            "title": alert.title,
            "message": alert.message,
            "value": Decimal(str(alert.value)),     # DynamoDB needs Decimal, not float
            "severity": alert.severity.value,
            "status": alert.status.value,
            "raised_at": alert.raised_at.isoformat(),
        })

    # UML message 7: findActive (duplicate check)
    def find_active(self, rule_id: str, device_id: str) -> Optional[Alert]:
        items = self._scan(
            Attr("rule_id").eq(rule_id)
            & Attr("device_id").eq(device_id)
            & Attr("status").eq(AlertStatus.ACTIVE.value)
        )
        return self._to_alert(items[0]) if items else None

    # UML message 12: findAllActive (GET /alerts)
    def find_all_active(self) -> list[Alert]:
        items = self._scan(Attr("status").eq(AlertStatus.ACTIVE.value))
        alerts = [self._to_alert(item) for item in items]
        return sorted(alerts, key=lambda a: a.raised_at, reverse=True)

    def _scan(self, condition) -> list[dict]:
        """Read all matching items (DynamoDB returns big results in pages)."""
        response = self._table.scan(FilterExpression=condition)
        items = response["Items"]
        while "LastEvaluatedKey" in response:
            response = self._table.scan(FilterExpression=condition,
                                        ExclusiveStartKey=response["LastEvaluatedKey"])
            items += response["Items"]
        return items

    # a DynamoDB item (dict) -> an Alert object
    def _to_alert(self, item: dict) -> Alert:
        return Alert(
            id=item["id"],
            rule_id=item["rule_id"],
            device_id=item["device_id"],
            title=item["title"],
            message=item["message"],
            value=float(item["value"]),
            severity=AlertSeverity(item["severity"]),
            status=AlertStatus(item["status"]),
            raised_at=datetime.fromisoformat(item["raised_at"]),
        )