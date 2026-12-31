"""Get text out of PDFs, images and text files."""
from __future__ import annotations

import io
import logging
import shutil

import pymupdf
from PIL import Image, ImageOps

from app.services import ai

log = logging.getLogger("jurispath.extract")
Image.MAX_IMAGE_PIXELS = 60_000_000
MAX_PAGES = 40
MAX_CHARS = 120_000


def _tesseract(image: Image.Image) -> str:
    if not shutil.which("tesseract"):
        return ""
    import pytesseract
    try:
        available = set(pytesseract.get_languages(config=""))
        langs = "+".join(code for code in ("eng", "hin", "ben") if code in available) or "eng"
        return pytesseract.image_to_string(image, lang=langs, timeout=25).strip()
    except (RuntimeError, OSError, pytesseract.TesseractError) as exc:
        log.warning("OCR failed: %s", type(exc).__name__)
        return ""


def _open_image(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((2200, 2200))
    return image


def _jpeg(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return out.getvalue()


def _read_images(images: list[Image.Image], allow_ai: bool) -> tuple[str, str]:
    text = "\n\n".join(filter(None, (_tesseract(i) for i in images)))
    if len(text) >= 40:
        return text, "ocr"
    if allow_ai and ai.enabled():
        try:
            reply = ai.read_image([("image/jpeg", _jpeg(i)) for i in images[:4]],
                                  "Transcribe all text in these images exactly, in the original language and reading order. "
                                  "Output only the text. If there is none, output NONE.")
            if reply.strip().upper() != "NONE":
                return reply, "ai"
        except ai.AIUnavailable:
            pass
    return text, "ocr" if text else "none"


def extract_text(mime: str, data: bytes, allow_ai: bool = False) -> tuple[str, str]:
    """Returns (text, method) where method is text | ocr | ai | none. Never raises on bad files."""
    try:
        if mime == "text/plain":
            return data.decode("utf-8", errors="replace")[:MAX_CHARS], "text"
        if mime == "application/pdf":
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                if pdf.needs_pass:
                    return "", "locked"
                pages = [pdf[i] for i in range(min(len(pdf), MAX_PAGES))]
                text = "\n\n".join(p.get_text("text").strip() for p in pages).strip()
                if len(text) >= 40:
                    return text[:MAX_CHARS], "text"
                scans = []
                for page in pages[:6]:
                    pix = page.get_pixmap(dpi=170, alpha=False)
                    scans.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
            text, method = _read_images(scans, allow_ai)
            return text[:MAX_CHARS], method
        if mime.startswith("image/"):
            text, method = _read_images([_open_image(data)], allow_ai)
            return text[:MAX_CHARS], method
        if mime.endswith("wordprocessingml.document"):
            return _docx(data)[:MAX_CHARS], "text"
    except Exception as exc:  # a damaged upload must never take the request down
        log.warning("Could not read a %s upload: %s", mime, type(exc).__name__)
    return "", "none"


def _docx(data: bytes) -> str:
    import re
    import zipfile
    from html import unescape
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        info = zf.getinfo("word/document.xml")
        if info.file_size > 20_000_000:
            return ""
        xml = zf.read(info).decode("utf-8", errors="replace")
    xml = re.sub(r"</w:p>|<w:br[^>]*/>", "\n", xml)
    return unescape(re.sub(r"<[^>]+>", "", xml)).strip()


def image_metadata(mime: str, data: bytes) -> dict:
    """Capture time, location and device from a photo's EXIF, if present."""
    if mime not in ("image/jpeg", "image/png", "image/webp"):
        return {}
    try:
        exif = Image.open(io.BytesIO(data)).getexif()
        detail, gps = exif.get_ifd(0x8769), exif.get_ifd(0x8825)
        out = {"taken_at": str(detail.get(36867) or exif.get(306) or ""),
               "device": " ".join(str(exif.get(t) or "").strip("\x00 ") for t in (271, 272)).strip()}
        if 2 in gps and 4 in gps:
            def degrees(v, ref, negative):
                value = float(v[0]) + float(v[1]) / 60 + float(v[2]) / 3600
                return round(-value if ref == negative else value, 6)
            out["latitude"] = degrees(gps[2], gps.get(1), "S")
            out["longitude"] = degrees(gps[4], gps.get(3), "W")
        return {k: v for k, v in out.items() if v not in ("", None)}
    except Exception:
        return {}
