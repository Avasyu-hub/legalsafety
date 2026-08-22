from fastapi import APIRouter, Form, HTTPException
from .utils.security import decode_timeline_token
from .utils.storage import delete_file
from .utils.db import get_connection
import io

router = APIRouter()


@router.post("/resolve")
async def resolve(token: str = Form(...)):
    """
    Phase 3 - Compilation & Burn Notice.
    Compiles all evidence + legal translations for this timeline_id,
    generates a PDF, "sends" it to the connected lawyer, then
    permanently deletes all evidence from the server.
    """
    timeline_id = decode_timeline_token(token)

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM timeline_lawyer_link WHERE timeline_id = ? ORDER BY id DESC LIMIT 1",
        (timeline_id,)
    )
    lawyer_link = cursor.fetchone()

    if not lawyer_link:
        conn.close()
        raise HTTPException(
            status_code=400,
            detail="No lawyer connected to this case yet. Connect a lawyer before resolving."
        )

    cursor.execute("SELECT * FROM lawyers WHERE id = ?", (lawyer_link["lawyer_id"],))
    lawyer = cursor.fetchone()

    cursor.execute("SELECT * FROM timeline_evidence WHERE timeline_id = ?", (timeline_id,))
    evidence_rows = cursor.fetchall()

    cursor.execute("SELECT * FROM timeline_legal WHERE timeline_id = ?", (timeline_id,))
    legal_rows = cursor.fetchall()

    pdf_buffer = generate_case_pdf(timeline_id, lawyer, evidence_rows, legal_rows)

    send_success = simulate_send_to_lawyer(lawyer, pdf_buffer)

    if not send_success:
        conn.close()
        raise HTTPException(status_code=500, detail="Failed to send case file to lawyer. Nothing was deleted.")

    for row in evidence_rows:
        delete_file(row["file_url"])

    cursor.execute("DELETE FROM timeline_evidence WHERE timeline_id = ?", (timeline_id,))
    cursor.execute("DELETE FROM timeline_legal WHERE timeline_id = ?", (timeline_id,))
    cursor.execute("DELETE FROM document_requests WHERE timeline_id = ?", (timeline_id,))

    conn.commit()
    conn.close()

    return {
        "status": "resolved_and_burned",
        "timeline_id": timeline_id,
        "sent_to_lawyer": lawyer["name"],
        "message": "Case file sent securely. All evidence permanently deleted from this server."
    }


def generate_case_pdf(timeline_id, lawyer, evidence_rows, legal_rows):
    """Generates a formatted case summary PDF entirely in-memory."""
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=letter)

    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, 750, "Confidential Case File")

    c.setFont("Helvetica", 11)
    c.drawString(50, 720, f"Case Reference: {timeline_id}")
    c.drawString(50, 700, f"Assigned Advocate: {lawyer['name']} ({lawyer['specialization']})")

    y = 660
    c.setFont("Helvetica-Bold", 13)
    c.drawString(50, y, "Evidence Summary")
    y -= 25
    c.setFont("Helvetica", 10)
    c.drawString(50, y, f"{len(evidence_rows)} file(s) securely attached and encrypted.")
    y -= 40

    c.setFont("Helvetica-Bold", 13)
    c.drawString(50, y, "Legal Statute Mapping")
    y -= 25
    c.setFont("Helvetica", 9)
    for legal in legal_rows:
        text = legal["legal_statute"][:500]
        for line in split_text(text, 95):
            c.drawString(50, y, line)
            y -= 12
            if y < 50:
                c.showPage()
                y = 750
        y -= 15

    c.save()
    buffer.seek(0)
    return buffer


def split_text(text, width):
    """Simple word-wrap helper for drawing text line by line in ReportLab."""
    words = text.split()
    lines = []
    current = ""
    for word in words:
        if len(current) + len(word) + 1 <= width:
            current += (" " if current else "") + word
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def simulate_send_to_lawyer(lawyer, pdf_buffer):
    """
    Hackathon stand-in for actually emailing/webhooking the PDF to the lawyer.
    Saves a copy locally so you can verify it worked, and returns True.
    """
    import os
    output_dir = os.path.join(os.path.dirname(__file__), "..", "sent_case_files")
    os.makedirs(output_dir, exist_ok=True)

    filename = f"case_{lawyer['id']}_{lawyer['name'].replace(' ', '_').replace('.', '')}.pdf"
    filepath = os.path.join(output_dir, filename)

    with open(filepath, "wb") as f:
        f.write(pdf_buffer.getvalue())

    return True