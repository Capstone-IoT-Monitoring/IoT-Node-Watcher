from datetime import datetime
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel
from domain.entities import Reading

router = APIRouter()
from domain.alert_evaluation_engine import AlertEvaluationEngine
from domain.entities import AlertRule, AlertSeverity

SAMPLE_RULES = [   # temporary: Round C moves these into storage
    AlertRule("r1", "High Temperature", "temp-01", "temperature", ">", 30.0, AlertSeverity.CRITICAL),
    AlertRule("r2", "Low Temperature",  "temp-01", "temperature", "<", 5.0,  AlertSeverity.WARNING),
]
engine = AlertEvaluationEngine(SAMPLE_RULES)

class ReadingRequest(BaseModel):
    device_id: str
    metric: str
    value: float
    timestamp: Optional[datetime] = None
@router.post("/readings")
def receive_reading(request: ReadingRequest):
    reading = Reading(
        device_id=request.device_id,
        metric=request.metric,
        value=request.value,
        timestamp=request.timestamp or datetime.utcnow()
    )
    print("Received reading:", reading)
    # Here you would typically process the reading, e.g., store it in a database or trigger alerts
    alerts = engine.evaluate(reading)
    return {"alerts": alerts}