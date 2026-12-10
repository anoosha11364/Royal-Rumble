"""Run the simulation server:  python -m uvicorn app.main:app --port 8000   (docs at /docs)"""
from fastapi import FastAPI

from app.api.routes import router

app = FastAPI(title="Royal Rumble Simulation API", version="1.0.0")
app.include_router(router)
