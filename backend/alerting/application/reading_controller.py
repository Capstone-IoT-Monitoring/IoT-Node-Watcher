from datetime import datetime
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel
from domain.entities import Reading

router = APIRouter()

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
    return {"message": "Reading received", "reading": reading}