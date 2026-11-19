from domain.entities import AlertRule, AlertSeverity
from domain.alert_manager import AlertManager
from infrastructure.memory_alert_repository import MemoryAlertRepository
from domain.alert_evaluation_engine import AlertEvaluationEngine
SAMPLE_RULES = [   # temporary: Round C moves these into storage
    AlertRule("r1", "High Temperature", "temp-01", "temperature", ">", 30.0, AlertSeverity.CRITICAL),
    AlertRule("r2", "Low Temperature",  "temp-01", "temperature", "<", 5.0,  AlertSeverity.WARNING),
]
alert_repository = MemoryAlertRepository()
engine = AlertEvaluationEngine(SAMPLE_RULES, alert_repository)
alert_manager = AlertManager(alert_repository)