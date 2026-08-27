from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os

from app.routers.case import router as case_router
from app.routers.case_execution import router as case_execution_router
from app.routers.legal_dna import router as legal_dna_router
from app.routers.rights_radar import router as rights_radar_router
from app.routers.justice_router import router as justice_router_router
from app.routers.features import (
    legallens_router,
    scamshield_router,
    advocate_connect_router,
    survivor_router,
)
from app.routers.roi_calculator import router as roi_calculator_router
from app.routers.evidence_vault import router as evidence_vault_router
from app.services.database import init_db

app = FastAPI(title="JurisPath Legal Intelligence & Safety API", version="1.0.0")

# CORS middleware for local frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(legal_dna_router)
app.include_router(rights_radar_router)
app.include_router(justice_router_router)
app.include_router(case_router)
app.include_router(case_execution_router)

# Features
app.include_router(legallens_router)
app.include_router(scamshield_router)
app.include_router(advocate_connect_router)
app.include_router(survivor_router)
app.include_router(roi_calculator_router)
app.include_router(evidence_vault_router)

init_db()

@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    return {"status": "ok"}

# Mount root directory for static serving if running directly under uvicorn
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if os.path.exists(root_dir):
    app.mount("/static", StaticFiles(directory=root_dir, html=True), name="static")
