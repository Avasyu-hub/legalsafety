from fastapi import APIRouter, Form
from .utils.db import get_connection
from .utils.security import decode_timeline_token
import math

router = APIRouter()


def calculate_distance(lat1, lon1, lat2, lon2):
    """
    Calculates distance in kilometers between two GPS points
    using the Haversine formula.
    """
    R = 6371  # Earth's radius in km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


@router.post("/find-lawyers")
async def find_lawyers(
    token: str = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...)
):
    """
    Finds the nearest available lawyers to the user's location,
    sorted closest first.
    """
    # Validate the session is legitimate
    decode_timeline_token(token)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM lawyers")
    lawyers = cursor.fetchall()
    conn.close()

    results = []
    for lawyer in lawyers:
        distance = calculate_distance(latitude, longitude, lawyer["latitude"], lawyer["longitude"])
        results.append({
            "id": lawyer["id"],
            "name": lawyer["name"],
            "specialization": lawyer["specialization"],
            "distance_km": round(distance, 2)
        })

    results.sort(key=lambda x: x["distance_km"])
    return {"lawyers": results}


@router.post("/connect-lawyer")
async def connect_lawyer(
    token: str = Form(...),
    lawyer_id: int = Form(...)
):
    """
    Links the user's timeline_id to a chosen lawyer.
    """
    timeline_id = decode_timeline_token(token)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO timeline_lawyer_link (timeline_id, lawyer_id, status) VALUES (?, ?, ?)",
        (timeline_id, lawyer_id, "pending")
    )
    conn.commit()
    conn.close()

    return {"status": "pending", "timeline_id": timeline_id, "lawyer_id": lawyer_id}

@router.get("/lawyer-pending-requests")
async def lawyer_pending_requests(lawyer_id: int):
    """
    Lets a lawyer see all survivor connection requests waiting for their response.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM timeline_lawyer_link WHERE lawyer_id = ? AND status = 'pending'",
        (lawyer_id,)
    )
    rows = cursor.fetchall()
    conn.close()

    return {
        "pending_requests": [
            {
                "id": row["id"],
                "timeline_id": row["timeline_id"],
                "created_at": row["created_at"]
            }
            for row in rows
        ]
    }


@router.post("/lawyer-respond")
async def lawyer_respond(
    link_id: int = Form(...),
    action: str = Form(...)  # "accept" or "reject"
):
    """
    Lawyer accepts or rejects a specific survivor connection request.
    """
    if action not in ("accept", "reject"):
        return {"error": "action must be 'accept' or 'reject'"}

    new_status = "connected" if action == "accept" else "rejected"

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE timeline_lawyer_link SET status = ? WHERE id = ?",
        (new_status, link_id)
    )
    conn.commit()
    updated = cursor.rowcount
    conn.close()

    if updated == 0:
        return {"error": "No connection request found with that ID"}

    return {"status": new_status, "link_id": link_id}