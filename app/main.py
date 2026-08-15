from fastapi import FastAPI

from app.routers.legal_dna import router as legal_dna_router

app = FastAPI(title="Nyaya360 Legal DNA API", version="1.0.0")
app.include_router(legal_dna_router)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
