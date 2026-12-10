from datetime import datetime

from domain.entities import Alert, AlertStatus
from domain.exceptions import AlertNotFound, InvalidAlertTransition
from domain.repositories import IAlertRepository


class AlertManager:
    def __init__(self, alert_repository: IAlertRepository):
        self._alert_repository = alert_repository

    def get_active_alerts(self) -> list[Alert]:
        return self._alert_repository.find_all_active()

    def acknowledge(self, alert_id: str) -> Alert:
        alert = self._find_or_raise(alert_id)                           # hop 3: get the one item
        if alert.status != AlertStatus.ACTIVE:                          # hop 5: only ACTIVE -> ACKNOWLEDGED
            raise InvalidAlertTransition(
                f"Cannot acknowledge an alert that is {alert.status.value}"
            )
        alert.status = AlertStatus.ACKNOWLEDGED
        alert.acknowledged_at = datetime.now()                          # same clock as raised_at
        self._alert_repository.update(alert)                            # hop 6: store it back
        return alert

    def resolve(self, alert_id: str) -> Alert:
        alert = self._find_or_raise(alert_id)
        if alert.status == AlertStatus.RESOLVED:                        # ACTIVE or ACKNOWLEDGED -> RESOLVED
            raise InvalidAlertTransition("Alert is already RESOLVED")
        alert.status = AlertStatus.RESOLVED
        alert.resolved_at = datetime.now()
        self._alert_repository.update(alert)
        return alert

    def _find_or_raise(self, alert_id: str) -> Alert:
        alert = self._alert_repository.find_by_id(alert_id)
        if alert is None:
            raise AlertNotFound(alert_id)
        return alert
