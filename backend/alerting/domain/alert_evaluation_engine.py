from datetime import datetime
import uuid
from domain.repositories import IAlertRepository

from domain.entities import Alert, AlertRule, AlertStatus, Reading

class AlertEvaluationEngine:
    def __init__(self, rules: list[AlertRule], alert_repository: IAlertRepository):
        self._rules = rules
        self._alert_repository = alert_repository
        # self._saved_alerts: list[Alert] = []
    def evaluate(self, reading: Reading) -> list[Alert]:
        if not self._validate(reading):
            return []
        rules = [r for r in self._rules
                 if r.enabled and r.device_id == reading.device_id
                 and r.metric == reading.metric]
        alerts = []
        for rule in rules:
            if self._matches(rule, reading):
                if self._is_duplicate(rule, reading.device_id):
                    continue
                alert = self._create_alert(rule, reading)
                self._alert_repository.save(alert)
                alerts.append(alert)
        return alerts
    def _validate(self, reading: Reading) -> bool:
        return bool(reading.device_id) and bool(reading.metric)
    def _matches(self, rule: AlertRule, reading: Reading) -> bool:
        if rule.operator == ">":
            return reading.value > rule.threshold
        if rule.operator == "<":
            return reading.value < rule.threshold
        return False
    def _create_alert(self, rule: AlertRule, reading: Reading) -> Alert:
        direction = "above" if rule.operator == ">" else "below"
        return Alert(
            id=str(uuid.uuid4()),
            rule_id=rule.id,
            device_id=reading.device_id,
            title=rule.name,
            message=f"{rule.metric} value {reading.value} is {direction} threshold {rule.threshold}",
            value=reading.value,
            severity=rule.severity,
            status=AlertStatus.ACTIVE,
            raised_at=datetime.now()

        )
    def _is_duplicate(self, rule: AlertRule, device_id: str) -> bool:
        return self._alert_repository.find_active(rule.id, device_id) is not None