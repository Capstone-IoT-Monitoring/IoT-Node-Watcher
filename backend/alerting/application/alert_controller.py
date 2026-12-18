# { "device_id": "temp-01", "metric": "temperature", "value": 35}

from fastapi import APIRouter, HTTPException

from domain.exceptions import AlertNotFound, InvalidAlertTransition
from setup import alert_manager

router = APIRouter()


@router.get("/alerts")
def get_active_alerts():
    alerts = alert_manager.get_active_alerts()
    return {"alerts": alerts}


@router.patch("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: str):
    try:
        alert = alert_manager.acknowledge(alert_id)
    except AlertNotFound:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    except InvalidAlertTransition as error:
        raise HTTPException(status_code=409, detail=str(error))
    return {"alert": alert}


@router.patch("/alerts/{alert_id}/resolve")
def resolve_alert(alert_id: str):
    try:
        alert = alert_manager.resolve(alert_id)
    except AlertNotFound:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")
    except InvalidAlertTransition as error:
        raise HTTPException(status_code=409, detail=str(error))
    return {"alert": alert}
