from datetime import datetime
from domain.alert_evaluation_engine import AlertEvaluationEngine
from domain.entities import AlertRule, Reading, AlertSeverity, AlertStatus
from infrastructure.memory_alert_repository import MemoryAlertRepository
HIGH = AlertRule("r1", "High Temperature", "temp-01", "temperature", ">", 30.0, AlertSeverity.CRITICAL )
LOW = AlertRule("r2", "Low Temperature", "temp-01", "temperature", "<", 5.0, AlertSeverity.WARNING)
def make_engine(rules=None):
     """A fresh engine + empty memory repo for every test (tests must not share state)."""
     repo = MemoryAlertRepository()
     engine = AlertEvaluationEngine(rules or [HIGH, LOW], repo)
     return engine, repo
def reading(value, device_id="temp-01", metric="temperature"):
     return Reading(device_id, metric, value, datetime.now())
def test_value_above_threshold_raises_and_saves_alert():
     engine, repo = make_engine()
     alerts = engine.evaluate(reading(35))
     assert len(alerts) == 1
     assert alerts[0].rule_id == "r1"
     assert alerts[0].status == AlertStatus.ACTIVE
     assert repo.find_all_active() == alerts
def test_normal_value_raises_nothing():
     engine, repo = make_engine()
     assert engine.evaluate(reading(20)) == []
     assert repo.find_all_active() == []
def test_value_below_threshold_raises_low_alert():
     engine, repo = make_engine()
     alerts = engine.evaluate(reading(2))
     assert [a.rule_id for a in alerts] == ["r2"]
     assert "below" in alerts[0].message
def test_duplicate_active_alert_is_not_raised_again():
     engine, repo = make_engine()
     engine.evaluate(reading(35))
     assert engine.evaluate(reading(36)) == []
     assert len(repo.find_all_active()) == 1
def test_other_device_is_ignored():
     engine, _ = make_engine()
     assert engine.evaluate(reading(35, device_id="temp-99")) == []
def test_disabled_rule_is_ignored():
    off = AlertRule("r3", "Off", "temp-01", "temperature", ">", 30.0, AlertSeverity.CRITICAL, enabled=False)
    engine, _ = make_engine([off])
    assert engine.evaluate(reading(35)) == []


# Alternate: invalid reading (no device id) -> rejected
def test_reading_without_device_id_is_rejected():
    engine, _ = make_engine()
    assert engine.evaluate(reading(35, device_id="")) == []

# --- Anomaly detection: physically impossible readings = sensor fault ---
def test_impossible_value_creates_sensor_fault():
    engine, repo = make_engine()
    alerts = engine.evaluate(reading(500))
    assert len(alerts) == 1
    assert alerts[0].title == "Sensor Fault"
    assert "possible sensor fault" in alerts[0].message
    assert repo.find_all_active() == alerts
def test_sensor_fault_skips_normal_rules():
    engine, _ = make_engine()
    alerts = engine.evaluate(reading(500))
    assert all(a.rule_id != "r1" for a in alerts)
def test_repeated_sensor_fault_is_not_raised_again():
    engine, repo = make_engine()
    engine.evaluate(reading(500))
    assert engine.evaluate(reading(600)) == []
    assert len(repo.find_all_active()) == 1
