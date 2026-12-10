from typing import Optional

from domain.entities import Alert, AlertStatus
from domain.repositories import IAlertRepository

OPEN_STATUSES = (AlertStatus.ACTIVE, AlertStatus.ACKNOWLEDGED)


class MemoryAlertRepository(IAlertRepository):
    def __init__(self):
        self._alerts: list[Alert] = []

    def save(self, alert: Alert) -> None:
        self._alerts.append(alert)

    def update(self, alert: Alert) -> None:
        for index, stored in enumerate(self._alerts):
            if stored.id == alert.id:
                self._alerts[index] = alert
                return

    def find_active(self, rule_id: str, device_id: str) -> Optional[Alert]:
        for alert in self._alerts:
            if (alert.rule_id == rule_id and alert.device_id == device_id
                    and alert.status in OPEN_STATUSES):
                return alert
        return None

    def find_all_active(self) -> list[Alert]:
        open_alerts = [alert for alert in self._alerts if alert.status in OPEN_STATUSES]
        return sorted(open_alerts, key=lambda a: a.raised_at, reverse=True)

    def find_by_id(self, alert_id: str) -> Optional[Alert]:
        for alert in self._alerts:
            if alert.id == alert_id:
                return alert
        return None
