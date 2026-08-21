from fastapi import APIRouter, Form
from .db import get_connection, init_db
import math

router = APIRouter()

init_db()


def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


@router.post("/find-advocates")
async def find_advocates(latitude: float = Form(...), longitude: float = Form(...)):
    """
    General-purpose advocate search, open to any user (no session required).
    Returns advocates sorted nearest-first.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM advocates")
    advocates = cursor.fetchall()
    conn.close()

    results = []
    for adv in advocates:
        distance = calculate_distance(latitude, longitude, adv["latitude"], adv["longitude"])
        results.append({
            "id": adv["id"],
            "name": adv["name"],
            "specialization": adv["specialization"],
            "bio": adv["bio"],
            "distance_km": round(distance, 2)
        })

    results.sort(key=lambda x: x["distance_km"])
    return {"advocates": results}


@router.post("/connect-advocate")
async def connect_advocate(
    advocate_id: int = Form(...),
    user_name: str = Form(None),
    message: str = Form(None)
):
    """
    Any user can request to connect with an advocate. No JWT/session needed
    — this is a standalone general feature, not tied to the survivor flow.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO advocate_connections (user_name, advocate_id, message, status) VALUES (?, ?, ?, ?)",
        (user_name, advocate_id, message, "pending")
    )
    conn.commit()
    conn.close()

    return {"status": "requested", "advocate_id": advocate_id}


@router.get("/pending-requests")
async def pending_requests(advocate_id: int):
    """
    Lets an advocate see all requests waiting for their response.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM advocate_connections WHERE advocate_id = ? AND status = 'pending'",
        (advocate_id,)
    )
    rows = cursor.fetchall()
    conn.close()

    return {
        "pending_requests": [
            {
                "id": row["id"],
                "user_name": row["user_name"],
                "message": row["message"],
                "created_at": row["created_at"]
            }
            for row in rows
        ]
    }


@router.post("/respond-request")
async def respond_request(
    connection_id: int = Form(...),
    action: str = Form(...)  # "accept" or "reject"
):
    """
    Advocate accepts or rejects a specific connection request.
    """
    if action not in ("accept", "reject"):
        return {"error": "action must be 'accept' or 'reject'"}

    new_status = "connected" if action == "accept" else "rejected"

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE advocate_connections SET status = ? WHERE id = ?",
        (new_status, connection_id)
    )
    conn.commit()
    updated = cursor.rowcount
    conn.close()

    if updated == 0:
        return {"error": "No connection request found with that ID"}

    return {"status": new_status, "connection_id": connection_id}