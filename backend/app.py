from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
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
app = FastAPI(title="Legal Safety Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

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
@app.get("/")
def root():
    return {"status": "Backend is running"}