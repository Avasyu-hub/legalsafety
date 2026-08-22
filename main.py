from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from api.provenance import router as provenance_router
from api.court_simulator import router as court_simulator_router
from api.roi_calculator import router as roi_calculator_router
from legallens import router as legallens_router
from scamshield import router as scamshield_router
from survivor.session import router as survivor_router
from survivor.lawyer_match import router as lawyer_match_router
from survivor.documents import router as documents_router
from survivor.case_filing import router as case_filing_router
from survivor.resolve import router as resolve_router
from survivor.vault import router as vault_router
from survivor.health_bridge import router as health_bridge_router
from advocate_connect.main import router as advocate_connect_router
from config import settings
from services.nemotron import nemotron_client
from services.llm import openrouter_client
from services.tts import sarvam_tts_client
from database import init_db
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    audio_dir = Path("./audio_cache")
    audio_dir.mkdir(exist_ok=True)
    yield
    await nemotron_client.close()
    await openrouter_client.close()
    await sarvam_tts_client.close()
app = FastAPI(
    title="LegalSafety API",
    description="Legal document analysis and court simulation API",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(provenance_router, prefix="/api/v1")
app.include_router(court_simulator_router, prefix="/api/v1")
app.include_router(roi_calculator_router, prefix="/api")
app.include_router(legallens_router, prefix="/legallens", tags=["LegalLens"])
app.include_router(scamshield_router, prefix="/scamshield", tags=["ScamShield"])
app.include_router(survivor_router, prefix="/api/v1/survivor", tags=["Survivor"])
app.include_router(lawyer_match_router, prefix="/api/v1/survivor", tags=["Survivor - Lawyer"])
app.include_router(documents_router, prefix="/api/v1/survivor", tags=["Survivor - Documents"])
app.include_router(case_filing_router, prefix="/api/v1/survivor", tags=["Survivor - Case Filing"])
app.include_router(resolve_router, prefix="/api/v1/survivor", tags=["Survivor - Resolve"])
app.include_router(vault_router, prefix="/api/v1/survivor", tags=["Survivor - Vault"])
app.include_router(health_bridge_router, prefix="/api/v1/survivor", tags=["Survivor - Health Bridge"])
app.include_router(advocate_connect_router, prefix="/api/v1/advocate-connect", tags=["Advocate Connect"])
app.mount("/audio", StaticFiles(directory="./audio_cache"), name="audio")
@app.get("/health")
async def health_check():
    return {"status": "healthy"}
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port)