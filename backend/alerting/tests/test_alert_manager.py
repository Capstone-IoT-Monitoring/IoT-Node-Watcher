from datetime import datetime

import pytest

from domain.alert_manager import AlertManager
from domain.entities import Alert, AlertSeverity, AlertStatus
from domain.exceptions import AlertNotFound, InvalidAlertTransition
from infrastructure.memory_alert_repository import MemoryAlertRepository


def make_alert(alert_id: str = "a1", status: AlertStatus = AlertStatus.ACTIVE) -> Alert:
    return Alert(
        id=alert_id, rule_id="r1", device_id="temp-01", title="High temperature",
        message="temperature 35.0 > 30", value=35.0, severity=AlertSeverity.CRITICAL,
        status=status, raised_at=datetime.now(),
    )


def make_manager(*alerts: Alert):
    repo = MemoryAlertRepository()
    for alert in alerts:
        repo.save(alert)
    return AlertManager(repo), repo


# ---------- Acknowledge Alert ----------

def test_acknowledge_active_alert_sets_status_and_time():
    manager, repo = make_manager(make_alert())
    alert = manager.acknowledge("a1")
    assert alert.status == AlertStatus.ACKNOWLEDGED
    assert alert.acknowledged_at is not None
    assert repo.find_by_id("a1").status == AlertStatus.ACKNOWLEDGED


def test_acknowledge_unknown_id_raises_not_found():
    manager, _ = make_manager()
    with pytest.raises(AlertNotFound):
        manager.acknowledge("does-not-exist")


def test_acknowledge_twice_raises_invalid_transition():
    manager, _ = make_manager(make_alert())
    manager.acknowledge("a1")
    with pytest.raises(InvalidAlertTransition):
        manager.acknowledge("a1")


def test_cannot_acknowledge_resolved_alert():
    manager, _ = make_manager(make_alert(status=AlertStatus.RESOLVED))
    with pytest.raises(InvalidAlertTransition):
        manager.acknowledge("a1")


def test_acknowledged_alert_still_listed_as_open():
    manager, _ = make_manager(make_alert())
    manager.acknowledge("a1")
    assert [a.id for a in manager.get_active_alerts()] == ["a1"]


# ---------- Resolve Alert ----------

def test_resolve_active_alert_sets_status_and_time():
    manager, repo = make_manager(make_alert())
    alert = manager.resolve("a1")
    assert alert.status == AlertStatus.RESOLVED
    assert alert.resolved_at is not None
    assert repo.find_by_id("a1").status == AlertStatus.RESOLVED


def test_resolve_acknowledged_alert_removes_it_from_list():
    manager, _ = make_manager(make_alert())
    manager.acknowledge("a1")
    manager.resolve("a1")
    assert manager.get_active_alerts() == []


def test_resolve_twice_raises_invalid_transition():
    manager, _ = make_manager(make_alert())
    manager.resolve("a1")
    with pytest.raises(InvalidAlertTransition):
        manager.resolve("a1")


def test_resolve_unknown_id_raises_not_found():
    manager, _ = make_manager()
    with pytest.raises(AlertNotFound):
        manager.resolve("does-not-exist")
