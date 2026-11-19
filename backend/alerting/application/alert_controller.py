from fastapi import APIRouter
from setup import alert_manager

router = APIRouter()

@router.get("/alerts")
def get_active_alerts():
    alerts = alert_manager.get_active_alerts()
    return {"alerts": alerts}