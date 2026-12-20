"""Decode a single upload in memory. Never open URLs or use client filenames as paths."""
from io import BytesIO
import logging
from pathlib import Path

from PIL import Image, ImageOps
from pypdf import PdfReader

# Malformed PDFs can otherwise emit parser diagnostics containing file contents.
logging.getLogger("pypdf").setLevel(logging.CRITICAL)
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 12_000_000
MAX_PAGES = 8
JOB_LIMIT = 12_000
CV_LIMIT = 20_000


class InputError(ValueError):
    """Safe validation message for display."""


def clean(value: str, limit: int) -> str:
    if len(value) > limit:
        raise InputError(f"Please shorten the text to {limit:,} characters.")
    if any(ord(c) < 32 and c not in "\n\t\r" for c in value):
        raise InputError("Unsupported characters detected. Paste readable plain text.")
    if sum(c.isalnum() for c in value) < 8:
        raise InputError("Too little readable text. Paste a longer description or try a clearer file.")
    return value.strip()


def check_size(data: bytes):
    if not data or len(data) > MAX_BYTES:
        raise InputError("Choose a non-empty file up to 5 MB.")


def screenshot(name: str, data: bytes) -> bytes:
    check_size(data)
    expected = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG"}.get(Path(name).suffix.lower())
    try:
        with Image.open(BytesIO(data), formats=["PNG", "JPEG"]) as image:
            if image.format != expected or getattr(image, "is_animated", False):
                raise InputError("Choose a single PNG or JPEG matching its filename.")
            if image.width * image.height > MAX_PIXELS or max(image.size) > 10000:
                raise InputError("Reduce the image to 12 megapixels and 10,000 pixels per side.")
            image.verify()
        with Image.open(BytesIO(data)) as image, BytesIO() as out:
            rgb = ImageOps.exif_transpose(image).convert("RGB")
            rgb.thumbnail((3072, 3072))
            rgb.info.clear()
            rgb.save(out, format="JPEG", quality=92)
            return out.getvalue()
    except InputError:
        raise
    except Exception:
        raise InputError("Cannot read this screenshot. Try a smaller PNG or JPEG.") from None


def pdf_text(name: str, data: bytes) -> str:
    check_size(data)
    if Path(name).suffix.lower() != ".pdf" or not data.startswith(b"%PDF-"):
        raise InputError("Choose a valid PDF with selectable text.")
    try:
        reader = PdfReader(BytesIO(data), strict=True)
        if reader.is_encrypted:
            raise InputError("Please use an unencrypted PDF or paste CV text.")
        if not 1 <= len(reader.pages) <= MAX_PAGES:
            raise InputError("Use a CV with 1 to 8 pages.")
        parts = []
        for page in reader.pages:
            parts.append(page.extract_text() or "")
            if sum(map(len, parts)) > CV_LIMIT:
                raise InputError("Your CV exceeds 20,000 characters.")
        return clean("\n".join(parts), CV_LIMIT)
    except InputError:
        raise
    except Exception:
        raise InputError("Cannot read this PDF. Paste your CV as plain text instead.") from None
