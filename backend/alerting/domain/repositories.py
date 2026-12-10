from abc import ABC, abstractmethod
from typing import Optional

from domain.entities import Alert


class IAlertRepository(ABC):

    @abstractmethod
    def save(self, alert: Alert) -> None:
        pass

    @abstractmethod
    def find_active(self, rule_id: str, device_id: str) -> Optional[Alert]:
        """The open (ACTIVE or ACKNOWLEDGED) alert for this rule + device, if any."""
        pass

    @abstractmethod
    def find_all_active(self) -> list[Alert]:
        """All open (ACTIVE or ACKNOWLEDGED) alerts, newest first."""
        pass

    @abstractmethod
    def find_by_id(self, alert_id: str) -> Optional[Alert]:
        pass

    @abstractmethod
    def update(self, alert: Alert) -> None:
        pass
