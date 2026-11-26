"""Turn an invoice file (PDF or image) into page images ready for the model.

Every page comes out as a JPEG whose longer side is at most max_side pixels.
The file type is detected from its content, not its name.
"""

import io
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps, UnidentifiedImageError

from config import settings

MAX_PAGES = 10  # invoices are short; refuse anything longer instead of silently dropping pages
JPEG_QUALITY = 85


def _to_jpeg(img: Image.Image, max_side: int) -> bytes:
    """RGB, shrunk to max_side (never enlarged), as JPEG bytes."""
    img = img.convert("RGB")
    img.thumbnail((max_side, max_side), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=JPEG_QUALITY)
    return buf.getvalue()


def _pdf_pages(data: bytes, max_side: int) -> list[bytes]:
    try:
        doc = pymupdf.open("pdf", data)
    except (RuntimeError, ValueError) as e:  # pymupdf raises these for broken files
        raise ValueError(f"cannot read PDF: {e}") from None
    with doc:
        if doc.page_count == 0:
            raise ValueError("PDF has no pages")
        if doc.page_count > MAX_PAGES:
            raise ValueError(f"PDF has {doc.page_count} pages; the limit is {MAX_PAGES}")
        pages = []
        for page in doc:  # one page in memory at a time
            zoom = max_side / max(page.rect.width, page.rect.height)
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            pages.append(_to_jpeg(Image.frombytes("RGB", (pix.width, pix.height), pix.samples), max_side))
        return pages


def _image_page(data: bytes, max_side: int) -> list[bytes]:
    try:
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img)  # phone photos are often stored sideways
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
        raise ValueError(f"not a supported image: {e}") from None
    return [_to_jpeg(img, max_side)]


def load_pages(source: Path | bytes, max_side: int | None = None) -> list[bytes]:
    """Load a PDF or image (path or raw bytes) and return one JPEG per page."""
    data = Path(source).read_bytes() if isinstance(source, (str, Path)) else source
    max_side = max_side or settings.max_image_side_px
    if data.startswith(b"%PDF"):
        return _pdf_pages(data, max_side)
    return _image_page(data, max_side)
