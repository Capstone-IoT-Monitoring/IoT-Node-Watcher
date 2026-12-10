import os
from domain.entities import AlertRule, AlertSeverity
from domain.alert_manager import AlertManager
from domain.alert_evaluation_engine import AlertEvaluationEngine
from infrastructure.sqlite_alert_repository import SqliteAlertRepository
SAMPLE_RULES = [   # temporary: Round C moves these into storage
    AlertRule("r1", "High Temperature", "temp-01", "temperature", ">", 30.0, AlertSeverity.CRITICAL),
    AlertRule("r2", "Low Temperature",  "temp-01", "temperature", "<", 5.0,  AlertSeverity.WARNING),
]
# STORAGE=dynamodb -> AWS DynamoDB; anything else -> local SQLite (fallback if the lab is down)
if os.getenv("STORAGE", "sqlite") == "dynamodb":
    from infrastructure.dynamo_alert_repository import DynamoAlertRepository
    alert_repository = DynamoAlertRepository()
else:
    alert_repository = SqliteAlertRepository()
    
engine = AlertEvaluationEngine(SAMPLE_RULES, alert_repository)
alert_manager = AlertManager(alert_repository)