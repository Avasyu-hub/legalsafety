"""PDF output with English, Hindi and Bengali text."""
from __future__ import annotations

import io
from datetime import date

import pymupdf
from fpdf import FPDF
from PIL import Image, ImageOps

from app.config import BASE_DIR
from app.services.textparse import inr, nice

FONTS = BASE_DIR / "data" / "fonts"
NAVY, GOLD, GREY, INK = (15, 28, 44), (115, 92, 0), (95, 105, 118), (28, 28, 26)


class Doc(FPDF):
    footer_text = ""

    def __init__(self, footer: str = ""):
        super().__init__(format="A4")
        self.footer_text = footer
        for family, prefix in (("sans", "NotoSans"), ("deva", "NotoSansDevanagari"), ("beng", "NotoSansBengali")):
            self.add_font(family, "", FONTS / f"{prefix}_400Regular.ttf")
            self.add_font(family, "B", FONTS / f"{prefix}_700Bold.ttf")
        self.set_fallback_fonts(["deva", "beng"], exact_match=False)
        self.set_text_shaping(True)
        self.set_margins(20, 18, 20)
        self.set_auto_page_break(True, 20)
        self.add_page()

    def footer(self):
        self.set_y(-14)
        self.set_font("sans", "", 7.5)
        self.set_text_color(*GREY)
        self.cell(0, 5, f"{self.footer_text}   Page {self.page_no()} of {{nb}}".strip(), align="C")

    def text_block(self, text: str, size: float = 10.5, bold: bool = False, color=INK, gap: float = 1.5, align: str = "L", mono: bool = False):
        self.set_font("sans", "B" if bold else "", size)
        self.set_text_color(*color)
        self.multi_cell(0, size * 0.52, text or " ", new_x="LMARGIN", new_y="NEXT", align=align, wrapmode="CHAR" if mono else "WORD")
        self.ln(gap)

    def heading(self, text: str):
        if self.get_y() > 250:
            self.add_page()
        self.ln(3)
        self.text_block(text, 13, True, NAVY, 0.5)
        self.set_draw_color(*GOLD)
        self.line(20, self.get_y(), 190, self.get_y())
        self.ln(3)


def _is_heading(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    return bool(letters) and len(line) < 100 and all(not c.islower() for c in letters) and any(c.isupper() for c in letters)


def document_pdf(title: str, body: str) -> bytes:
    pdf = Doc(footer="Draft prepared by the sender with JurisPath. Not legal advice.")
    pdf.set_title(title)
    for i, line in enumerate(body.replace("\r", "").split("\n")):
        line = line.rstrip()
        if not line:
            pdf.ln(2.6)
        elif _is_heading(line):
            pdf.text_block(line, 12.5 if i < 3 else 10.5, True, NAVY, 0.6, "C" if i < 3 else "L")
        elif line.startswith("Subject:"):
            pdf.text_block(line, 10.5, True, gap=0.6)
        else:
            pdf.text_block(line, 10.5, gap=0.6)
    return bytes(pdf.output())


def _append_exhibits(cover: bytes, files: list[tuple[int, object, bytes]]) -> bytes:
    out = pymupdf.open(stream=cover, filetype="pdf")
    for number, item, data in files:
        try:
            if item.mime == "application/pdf":
                with pymupdf.open(stream=data, filetype="pdf") as src:
                    if src.needs_pass:
                        continue
                    first = len(out)
                    out.insert_pdf(src, to_page=min(len(src), 30) - 1)
            elif item.mime.startswith("image/"):
                image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
                image.thumbnail((1600, 1600))
                buf = io.BytesIO()
                image.save(buf, "JPEG", quality=82)
                first = len(out)
                page = out.new_page(width=595, height=842)
                page.insert_image(pymupdf.Rect(40, 60, 555, 802), stream=buf.getvalue())
            else:
                continue
            out[first].insert_text((40, 30), f"Annexure {number}", fontsize=11, color=(0.06, 0.11, 0.17))
        except Exception:  # a damaged file is still listed in the index; skip its pages
            continue
    data = out.tobytes(garbage=3, deflate=True)
    out.close()
    return data


def case_file_pdf(case, category_label: str, facts: dict, check: dict, route: str, deadlines: list, evidence: list[tuple[object, bytes]]) -> bytes:
    pdf = Doc(footer=f"Case file prepared with JurisPath on {nice(date.today())}. Not legal advice.")
    pdf.set_title("Case file")
    pdf.text_block("Case file", 22, True, NAVY, 1)
    pdf.text_block(category_label, 12, False, GOLD, 4)
    for label, value in (("Prepared by", facts.get("claimant")), ("Against", facts.get("respondent")), ("Amount involved", inr(facts["amount"]) if facts.get("amount") else ""),
                         ("Place", ", ".join(filter(None, (facts.get("city"), facts.get("state"))))), ("Route chosen", route)):
        if value:
            pdf.text_block(f"{label}:  {value}", 10.5, gap=0.8)
    pdf.heading("Summary")
    pdf.text_block(facts.get("summary") or "")
    pdf.heading("Full account in the person's own words")
    pdf.text_block(case.story)
    if facts.get("events"):
        pdf.heading("Timeline")
        for e in facts["events"]:
            stamp = nice(date.fromisoformat(e["date"])) if e.get("date") else "Undated"
            pdf.text_block(f"{stamp}:  {e['text']}", gap=1)
    pdf.heading("What must be proved, and what supports it")
    for p in check["points"]:
        files = sorted({f for proof in p["proofs"] for f in proof["files"]})
        pdf.text_block(p["text"], 10.5, True, gap=0.3)
        pdf.text_block(("Supported by: " + ", ".join(files)) if files else "No evidence added yet", 9.5, color=GREY, gap=2)
    if deadlines:
        pdf.heading("Dates to watch")
        for d in deadlines:
            pdf.text_block(f"{nice(d.due_on)}:  {d.title}{' (done)' if d.done else ''}", gap=1)
    pdf.heading("Evidence index")
    if not evidence:
        pdf.text_block("No files added yet.", color=GREY)
    for i, (item, _) in enumerate(evidence, 1):
        pdf.text_block(f"Annexure {i}.  {item.filename}", 10.5, True, gap=0.2)
        extra = f"  Note: {item.note}" if item.note else ""
        pdf.text_block(f"Added {item.created_at:%d %b %Y, %H:%M} UTC.{extra}", 9, color=GREY, gap=0.2)
        pdf.text_block(f"SHA-256 {item.sha256}", 8, color=GREY, gap=2, mono=True)
    return _append_exhibits(bytes(pdf.output()), [(i, item, data) for i, (item, data) in enumerate(evidence, 1)])


def manifest_pdf(manifest: dict) -> bytes:
    pdf = Doc(footer="Provenance manifest by JurisPath. It shows a file has not changed since this date; it does not prove who made it.")
    pdf.text_block("Provenance manifest", 20, True, NAVY, 4)
    for key, value in (("File", manifest["filename"]), ("Size", f"{manifest['size']:,} bytes"), ("Type", manifest["mime"]), ("Recorded at", manifest["recorded_at"] + " UTC"),
                       ("Recorded from", manifest.get("source")), ("Photo taken at (from file data)", manifest.get("taken_at")), ("Device (from file data)", manifest.get("device")),
                       ("Location", manifest.get("location")), ("Note", manifest.get("note"))):
        if value:
            pdf.text_block(key, 8.5, color=GREY, gap=0.1)
            pdf.text_block(str(value), 11, gap=2)
    pdf.text_block("SHA-256 fingerprint", 8.5, color=GREY, gap=0.1)
    pdf.text_block(manifest["sha256"], 11, True, gap=2, mono=True)
    pdf.text_block("JurisPath seal", 8.5, color=GREY, gap=0.1)
    pdf.text_block(manifest["seal"], 9, gap=4, mono=True)
    pdf.heading("How to check this")
    pdf.text_block(f"Open {manifest['verify_url']}, choose the original file and paste the seal. The file is hashed on your device. If the fingerprint and seal match, "
                   "the file is identical to the one recorded here. Keep the original file and phone; a court may also need a certificate under section 63(4) of the "
                   "Bharatiya Sakshya Adhiniyam, 2023.")
    return bytes(pdf.output())
