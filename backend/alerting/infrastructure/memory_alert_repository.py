from domain.entities import Alert
from domain.repositories import IAlertRepository


class MemoryAlertRepository(IAlertRepository):
    def __init__(self):
        self._alerts: list[Alert] = []
    def save(self, alert: Alert):
        self._alerts.append(alert)
    def find_active(self, rule_id: str, device_id: str):
        for alert in self._alerts:
            if alert.rule_id == rule_id and alert.device_id == device_id and alert.status == "ACTIVE":
                return alert
        return None
    def find_all_active(self):
        return [alert for alert in self._alerts if alert.status == "ACTIVE"]
