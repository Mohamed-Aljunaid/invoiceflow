"""Tests for ingestion: PDFs and images to resized JPEG pages."""

import io

import pymupdf
import pytest
from PIL import Image

from ingest import load_pages
from ingest.loader import MAX_PAGES


def _size(jpeg: bytes) -> tuple[int, int]:
    img = Image.open(io.BytesIO(jpeg))
    assert img.format == "JPEG"
    return img.size


def _pdf(pages: int) -> bytes:
    doc = pymupdf.open()
    for i in range(pages):
        doc.new_page(width=595, height=842).insert_text((72, 72), f"page {i + 1}")
    return doc.tobytes()


def _image(size, mode="RGB", fmt="PNG", exif_orientation=None) -> bytes:
    img = Image.new(mode, size)
    buf = io.BytesIO()
    if exif_orientation:
        exif = Image.Exif()
        exif[0x0112] = exif_orientation
        img.save(buf, format=fmt, exif=exif)
    else:
        img.save(buf, format=fmt)
    return buf.getvalue()


def test_pdf_gives_one_resized_jpeg_per_page():
    pages = load_pages(_pdf(2), max_side=800)
    assert len(pages) == 2
    w, h = _size(pages[0])
    assert max(w, h) in (799, 800) and h > w  # portrait A4 kept


def test_large_png_with_alpha_is_shrunk_and_converted():
    (page,) = load_pages(_image((4000, 3000), mode="RGBA"), max_side=1600)
    assert _size(page) == (1600, 1200)


def test_small_image_is_not_enlarged():
    (page,) = load_pages(_image((300, 200), fmt="JPEG"), max_side=1600)
    assert _size(page) == (300, 200)


def test_exif_rotation_is_applied():
    # orientation 6 = stored sideways, displayed rotated 90 degrees
    (page,) = load_pages(_image((400, 200), fmt="JPEG", exif_orientation=6), max_side=1600)
    assert _size(page) == (200, 400)


def test_reads_from_path(tmp_path):
    f = tmp_path / "scan.webp"
    f.write_bytes(_image((100, 50), fmt="WEBP"))
    assert len(load_pages(f)) == 1


@pytest.mark.parametrize("data", [b"hello", b"%PDF-1.7 broken", _pdf(MAX_PAGES + 1)])
def test_bad_input_is_refused(data):
    with pytest.raises(ValueError):
        load_pages(data)
