from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from api.provenance import router as provenance_router
from api.court_simulator import router as court_simulator_router
from api.roi_calculator import router as roi_calculator_router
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
app.mount("/audio", StaticFiles(directory="./audio_cache"), name="audio")
@app.get("/health")
async def health_check():
    return {"status": "healthy"}
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port)