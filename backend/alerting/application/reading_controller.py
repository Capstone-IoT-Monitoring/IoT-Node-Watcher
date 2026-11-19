from datetime import datetime
from typing import Optional

from infrastructure.memory_alert_repository import MemoryAlertRepository
from fastapi import APIRouter
from pydantic import BaseModel
from setup import engine
from domain.entities import Reading

router = APIRouter()
from domain.alert_evaluation_engine import AlertEvaluationEngine
from domain.entities import AlertRule, AlertSeverity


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
    alerts = engine.evaluate(reading)
    return {"alerts": alerts}