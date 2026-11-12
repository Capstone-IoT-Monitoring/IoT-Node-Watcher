from fastapi import FastAPI
from application import reading_controller

app = FastAPI(title="Alerting Service")
app.include_router(reading_controller.router)
