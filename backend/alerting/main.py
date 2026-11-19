from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from application import reading_controller, alert_controller

app = FastAPI(title="Alerting Service")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)
app.include_router(reading_controller.router)
app.include_router(alert_controller.router)
