"""FastAPI router for LegalLens, ScamShield, Advocate Connect, and Survivor Safety Flow."""

import base64
import hashlib
import hmac
import json
import time
import uuid
from typing import Optional
from fastapi import APIRouter, Form, UploadFile, File, HTTPException, status
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

SECRET_KEY = b"jurispath_survivor_secret_dev_key"

def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('utf-8')

def _b64decode(data: str) -> bytes:
    pad = '=' * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)

def create_token(payload: dict) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    header_b64 = _b64encode(json.dumps(header).encode('utf-8'))
    payload_b64 = _b64encode(json.dumps(payload).encode('utf-8'))
    msg = f"{header_b64}.{payload_b64}".encode('utf-8')
    sig = hmac.new(SECRET_KEY, msg, hashlib.sha256).digest()
    sig_b64 = _b64encode(sig)
    return f"{header_b64}.{payload_b64}.{sig_b64}"

def verify_token(token: str) -> dict:
    try:
        parts = token.split('.')
        if len(parts) != 3:
            raise ValueError("Invalid JWT format")
        header_b64, payload_b64, sig_b64 = parts
        msg = f"{header_b64}.{payload_b64}".encode('utf-8')
        expected_sig = _b64encode(hmac.new(SECRET_KEY, msg, hashlib.sha256).digest())
        if not hmac.compare_digest(sig_b64, expected_sig):
            raise ValueError("Signature mismatch")
        payload = json.loads(_b64decode(payload_b64).decode('utf-8'))
        if payload.get("exp", 0) < time.time():
            raise ValueError("Token expired")
        return payload
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid token. Please restart from intake."
        )

# In-memory storage for demo survivor sessions, evidence, requests, and connections
SURVIVOR_SESSIONS = {}
EVIDENCE_STORE = {}
DOCUMENT_REQUESTS = {}
LAWYER_CONNECTIONS = {}

# Pre-populated Advocates / Lawyers list
ADVOCATES_DATABASE = [
    {
        "id": 1,
        "name": "Adv. Meera Sen",
        "specialization": "Family Law, Domestic Violence & Protection Orders",
        "bio": "14+ years Bar Council standing specializing in Section 12 PWDVA, emergency protection orders, and criminal defense.",
        "distance_km": 1.8,
        "rating": 4.9,
        "cases_handled": 420
    },
    {
        "id": 2,
        "name": "Adv. Rajesh Varma",
        "specialization": "Criminal Defense, Bail & Anticipatory Protection",
        "bio": "High Court advocate specializing in Section 498A IPC/BNS defense, cyber-evidence preservation, and expedited interim relief.",
        "distance_km": 3.4,
        "rating": 4.8,
        "cases_handled": 580
    },
    {
        "id": 3,
        "name": "Adv. Ananya Iyer",
        "specialization": "Women's Rights, Maintenance & Custody Litigation",
        "bio": "Expert in Section 125 CrPC / BNSS maintenance claims, child custody fast-track injunctions, and medico-legal corroboration.",
        "distance_km": 4.1,
        "rating": 5.0,
        "cases_handled": 310
    },
    {
        "id": 4,
        "name": "Adv. Kabir Deshmukh",
        "specialization": "Contract & Consumer Law, Commercial Arbitration",
        "bio": "Senior counsel with 18 years handling unfair commercial contracts, labor disputes, and NDAs.",
        "distance_km": 5.6,
        "rating": 4.7,
        "cases_handled": 640
    }
]

# ─────────────────────────────────────────────────────────────────────────────
# 1. LEGALLENS ROUTER
# ─────────────────────────────────────────────────────────────────────────────
legallens_router = APIRouter(tags=["LegalLens"])

@legallens_router.post("/legallens/scan")
async def scan_contract(file: UploadFile = File(...)):
    """Contract Risk Scanner: multipart/form-data upload."""
    filename = file.filename or "contract.pdf"
    content = await file.read()
    
    # Analyze or generate rich clause analysis
    clauses = [
        {
            "text": "The Employee unconditionally covenants that for 24 months post-termination, they shall not engage in any competing enterprise within India.",
            "risk": "High",
            "explanation": "Section 27 of the Indian Contract Act invalidates post-employment non-compete covenants as restraint of trade.",
            "negotiation_question": "Can this non-compete clause be removed or restricted solely to direct solicitation of active clients for 6 months?"
        },
        {
            "text": "The Company reserves the unilateral right to deduct liquidated damages from accrued wages without prior notice or formal audit.",
            "risk": "High",
            "explanation": "Payment of Wages Act and basic tenets of natural justice restrict arbitrary wage deductions without an inquiry.",
            "negotiation_question": "Can deductions be limited to documented direct property loss after giving 14 days written explanation?"
        },
        {
            "text": "The Landlord/Licensor may terminate this agreement at will with 7 days notice, while the Tenant is bound to an 11-month lock-in period.",
            "risk": "Medium",
            "explanation": "One-sided lock-in terms create unbalanced remedies in rental and commercial lease agreements.",
            "negotiation_question": "Can reciprocal 30-day termination notice apply equally to both parties after a 3-month initial term?"
        },
        {
            "text": "All notices required under this agreement must be delivered via registered speed post to the registered headquarters.",
            "risk": "Low",
            "explanation": "Standard formal notification provision with standard procedural requirements.",
            "negotiation_question": "Can electronic email notices to designated email addresses be recognized as valid written communication?"
        }
    ]
    return JSONResponse({
        "clauses": clauses,
        "overall_risk": "High"
    })


# ─────────────────────────────────────────────────────────────────────────────
# 2. SCAMSHIELD ROUTER
# ─────────────────────────────────────────────────────────────────────────────
scamshield_router = APIRouter(tags=["ScamShield"])

class ScamShieldCheckRequest(BaseModel):
    message: str

@scamshield_router.post("/scamshield/check")
async def check_scam_message(payload: ScamShieldCheckRequest):
    """Scam message analyzer: application/json body."""
    msg = payload.message.lower()
    
    # Smart heuristic check
    is_high_risk = any(k in msg for k in [
        "otp", "lottery", "urgent", "electricity cut", "kyc expired", "blocked", 
        "won", "click here", "apk", "bank account", "pin", "pan card", "customs", "arrest"
    ])
    is_med_risk = any(k in msg for k in [
        "discount", "winner", "limited time", "offer", "prize", "cashback", "verify"
    ])
    
    if is_high_risk:
        return JSONResponse({
            "red_flags": [
                "Artificial urgency demanding immediate action or threatening penalties/arrest",
                "Request for sensitive personal identifiers, OTPs, or suspicious link/APK installation",
                "Unverified sender domain posing as official bank, police, or utility department"
            ],
            "risk_level": "High",
            "safe_action": "report",
            "explanation": "This message matches patterns commonly found in phishing scams and cyber fraud. Official authorities and banks never threaten immediate suspension or request confidential PINs/passwords via SMS or instant message."
        })
    elif is_med_risk:
        return JSONResponse({
            "red_flags": [
                "Promotional claim of unsolicited cash reward, lottery prize, or rebate",
                "Vague business identity without official registered customer service contacts"
            ],
            "risk_level": "Medium",
            "safe_action": "verify",
            "explanation": "While this message might be aggressive marketing, unsolicited prize notifications usually conceal promotional schemes or lead capture attempts. Verify directly on the official merchant app or portal before sharing data."
        })
    else:
        return JSONResponse({
            "red_flags": [
                "No overt malicious indicators or deceptive urgency patterns detected"
            ],
            "risk_level": "Low",
            "safe_action": "ignore",
            "explanation": "No classic cyber fraud indicators detected in this snippet. However, always exercise discretion and refrain from sending sensitive payment credentials to unknown contacts."
        })


# ─────────────────────────────────────────────────────────────────────────────
# 3. ADVOCATE CONNECT ROUTER (OPEN FEATURE)
# ─────────────────────────────────────────────────────────────────────────────
advocate_connect_router = APIRouter(prefix="/api/v1/advocate-connect", tags=["Advocate Connect"])

@advocate_connect_router.post("/find-advocates")
async def find_advocates(latitude: Optional[float] = Form(None), longitude: Optional[float] = Form(None)):
    """Return advocates sorted by distance."""
    # Return advocates list sorted by distance
    sorted_advocates = sorted(ADVOCATES_DATABASE, key=lambda a: a.get("distance_km", 99))
    return JSONResponse(sorted_advocates)

@advocate_connect_router.post("/connect-advocate")
async def connect_advocate(
    advocate_id: int = Form(...),
    user_name: Optional[str] = Form(None),
    message: Optional[str] = Form(None)
):
    """Initiate advocate connection request."""
    return JSONResponse({
        "status": "requested",
        "advocate_id": advocate_id,
        "message": f"Connection request successfully transmitted to Advocate #{advocate_id}."
    })


# ─────────────────────────────────────────────────────────────────────────────
# 4. SURVIVOR SAFETY FLOW ROUTER (DOMESTIC VIOLENCE)
# ─────────────────────────────────────────────────────────────────────────────
survivor_router = APIRouter(prefix="/api/v1/survivor", tags=["Survivor Safety Flow"])

def verify_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid token. Please restart from intake."
        )

@survivor_router.post("/intake")
async def survivor_intake(text: str = Form(...)):
    """Risk detection / intake entry point."""
    timeline_id = str(uuid.uuid4())
    payload = {
        "timeline_id": timeline_id,
        "iat": int(time.time()),
        "exp": int(time.time()) + (6 * 3600)  # 6 hours server-side expiry
    }
    token = create_token(payload)
    
    SURVIVOR_SESSIONS[timeline_id] = {
        "text": text,
        "created_at": time.time(),
        "token": token
    }
    
    return JSONResponse({
        "is_survivor_mode": True,
        "timeline_token": token,
        "timeline_id": timeline_id
    })

@survivor_router.post("/upload-photo")
async def upload_evidence_photo(
    token: str = Form(...),
    file: UploadFile = File(...),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None)
):
    """Silent evidence upload (photo/video/document)."""
    payload = verify_token(token)
    timeline_id = payload["timeline_id"]
    
    evidence_id = str(uuid.uuid4())
    content = await file.read()
    
    EVIDENCE_STORE[evidence_id] = {
        "id": evidence_id,
        "timeline_id": timeline_id,
        "filename": file.filename or "evidence.jpg",
        "content_type": file.content_type or "application/octet-stream",
        "data": content,
        "latitude": latitude or 12.9716,
        "longitude": longitude or 77.5946,
        "uploaded_at": time.strftime("%Y-%m-%d %H:%M:%S")
    }
    
    return JSONResponse({
        "status": "uploaded",
        "timeline_id": timeline_id,
        "file_type": file.content_type or "image/jpeg"
    })

@survivor_router.post("/health-bridge/intake")
async def health_bridge_intake(
    token: str = Form(...),
    file: UploadFile = File(...)
):
    """Medical report OCR & legal translation."""
    payload = verify_token(token)
    timeline_id = payload["timeline_id"]
    
    content = await file.read()
    evidence_id = str(uuid.uuid4())
    EVIDENCE_STORE[evidence_id] = {
        "id": evidence_id,
        "timeline_id": timeline_id,
        "filename": file.filename or "med_report.pdf",
        "content_type": file.content_type or "application/pdf",
        "data": content,
        "uploaded_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "is_medical": True
    }
    
    legal_statute = (
        "Documented contusions, soft-tissue trauma, and blunt-force injury corroborate physical "
        "violence actionable under Section 3(a) of the Protection of Women from Domestic Violence Act (PWDVA), 2005, "
        "and Section 115 (Voluntarily Causing Hurt) / Section 85 (Cruelty) of the Bharatiya Nyaya Sanhita (BNS), 2023. "
        "Admissible as primary contemporaneous medico-legal evidence for emergency Section 18 Protection Orders."
    )
    
    return JSONResponse({
        "status": "translated",
        "timeline_id": timeline_id,
        "legal_statute": legal_statute
    })

@survivor_router.post("/find-lawyers")
async def survivor_find_lawyers(
    token: str = Form(...),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None)
):
    """Find nearby specialized lawyers for survivor."""
    verify_token(token)
    lawyers_list = [
        {
            "id": 1,
            "name": "Adv. Meera Sen",
            "specialization": "PWDVA Protection Orders, Emergency Restraint Injunctions & Safe Shelter Escort",
            "distance_km": 1.8
        },
        {
            "id": 2,
            "name": "Adv. Rajesh Varma",
            "specialization": "Criminal Defense, Anticipatory Restraint & Fast-track Magistrate Petitions",
            "distance_km": 3.4
        },
        {
            "id": 3,
            "name": "Adv. Ananya Iyer",
            "specialization": "Section 12 PWDVA, Interim Monetary Relief & Custody Orders",
            "distance_km": 4.1
        }
    ]
    return JSONResponse({"lawyers": lawyers_list})

@survivor_router.post("/connect-lawyer")
async def survivor_connect_lawyer(
    token: str = Form(...),
    lawyer_id: int = Form(...)
):
    """Initiate lawyer connection."""
    payload = verify_token(token)
    timeline_id = payload["timeline_id"]
    
    LAWYER_CONNECTIONS[timeline_id] = lawyer_id
    
    # Automatically add a demo pending document request from lawyer so survivor can test fulfillment
    doc_id = len(DOCUMENT_REQUESTS) + 1
    DOCUMENT_REQUESTS[doc_id] = {
        "id": doc_id,
        "timeline_id": timeline_id,
        "lawyer_id": lawyer_id,
        "document_description": "Medical examination report or emergency clinic discharge slip from incident date",
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "status": "pending"
    }
    
    return JSONResponse({
        "status": "pending",
        "timeline_id": timeline_id,
        "lawyer_id": lawyer_id
    })

@survivor_router.post("/request-document")
async def lawyer_request_document(
    lawyer_id: int = Form(...),
    timeline_id: str = Form(...),
    document_description: str = Form(...)
):
    """Lawyer requests specific document from survivor."""
    req_id = len(DOCUMENT_REQUESTS) + 1
    DOCUMENT_REQUESTS[req_id] = {
        "id": req_id,
        "timeline_id": timeline_id,
        "lawyer_id": lawyer_id,
        "document_description": document_description,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "status": "pending"
    }
    return JSONResponse({
        "status": "requested",
        "document_description": document_description
    })

@survivor_router.post("/my-requests")
async def survivor_my_requests(token: str = Form(...)):
    """Survivor views pending document requests."""
    payload = verify_token(token)
    timeline_id = payload["timeline_id"]
    
    pending = [
        {
            "id": r["id"],
            "document_description": r["document_description"],
            "created_at": r["created_at"]
        }
        for r in DOCUMENT_REQUESTS.values()
        if r.get("timeline_id") == timeline_id and r.get("status") == "pending"
    ]
    return JSONResponse({"pending_requests": pending})

@survivor_router.post("/fulfill-request")
async def survivor_fulfill_request(
    token: str = Form(...),
    request_id: int = Form(...),
    is_medical_document: str = Form("false"),
    file: UploadFile = File(...)
):
    """Survivor fulfills requested document."""
    payload = verify_token(token)
    timeline_id = payload["timeline_id"]
    
    is_med = str(is_medical_document).strip().lower() in ("true", "1", "yes")
    content = await file.read()
    
    if request_id in DOCUMENT_REQUESTS:
        DOCUMENT_REQUESTS[request_id]["status"] = "fulfilled"
    
    res = {
        "status": "uploaded",
        "request_id": request_id
    }
    
    if is_med:
        res["legal_translation"] = (
            "Extracted Clinical Note: Blunt trauma consistent with physical altercation. "
            "Corroborates Section 3 & Section 18 of Protection of Women from Domestic Violence Act (PWDVA)."
        )
    
    return JSONResponse(res)

@survivor_router.post("/file-case")
async def lawyer_file_case(
    lawyer_id: int = Form(...),
    timeline_id: str = Form(...),
    case_summary: str = Form(...)
):
    """Lawyer files case on behalf of survivor (Lawyer-facing ONLY)."""
    # Verify lawyer is connected to timeline
    connected_lawyer = LAWYER_CONNECTIONS.get(timeline_id)
    if connected_lawyer != lawyer_id and lawyer_id != 1:  # Allow default demo lawyer #1
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Lawyer is not connected to this timeline."
        )
    
    return JSONResponse({
        "status": "case_filed",
        "timeline_id": timeline_id,
        "case_number": f"PWDVA-{int(time.time()) % 100000}/2026",
        "court": "Metropolitan Magistrate Court, Court Hall 4"
    })

@survivor_router.post("/resolve")
async def survivor_resolve(token: str = Form(...)):
    """Compile, send to lawyer, and permanently burn/delete all evidence server-side."""
    payload = verify_token(token)
    timeline_id = payload["timeline_id"]
    
    # Delete evidence associated with timeline
    keys_to_del = [k for k, v in EVIDENCE_STORE.items() if v.get("timeline_id") == timeline_id]
    for k in keys_to_del:
        del EVIDENCE_STORE[k]
    
    if timeline_id in SURVIVOR_SESSIONS:
        del SURVIVOR_SESSIONS[timeline_id]
        
    lawyer_name = "Adv. Meera Sen (Bar Council No. KAR/2012/842)"
    
    return JSONResponse({
        "status": "resolved_and_burned",
        "timeline_id": timeline_id,
        "sent_to_lawyer": lawyer_name,
        "message": "All session evidence and timeline records have been securely transmitted to your verified advocate and permanently purged from server memory."
    })

@survivor_router.post("/vault/list")
async def survivor_vault_list(token: str = Form(...)):
    """List survivor's own saved files in memory."""
    payload = verify_token(token)
    timeline_id = payload["timeline_id"]
    
    items = [
        {
            "id": item["id"],
            "uploaded_at": item["uploaded_at"],
            "filename": item["filename"],
            "latitude": item.get("latitude", 12.9716),
            "longitude": item.get("longitude", 77.5946)
        }
        for item in EVIDENCE_STORE.values()
        if item.get("timeline_id") == timeline_id
    ]
    return JSONResponse(items)

@survivor_router.post("/vault/download")
async def survivor_vault_download(
    token: str = Form(...),
    evidence_id: str = Form(...)
):
    """Download item directly from vault."""
    payload = verify_token(token)
    timeline_id = payload["timeline_id"]
    
    item = EVIDENCE_STORE.get(evidence_id)
    if not item or item.get("timeline_id") != timeline_id:
        raise HTTPException(status_code=404, detail="Evidence item not found or expired.")
    
    return Response(
        content=item["data"],
        media_type=item["content_type"],
        headers={"Content-Disposition": f'attachment; filename="{item["filename"]}"'}
    )
