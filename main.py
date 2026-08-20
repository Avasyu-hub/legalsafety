from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.provenance import router as provenance_router
from api.roi_calculator import router as roi_calculator_router
from config import settings
from services.nemotron import nemotron_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await nemotron_client.close()


app = FastAPI(
    title="LegalSafety API",
    description="Legal document analysis and provenance extraction API",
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
app.include_router(roi_calculator_router, prefix="/api")

@app.get("/health")
async def health_check():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port)