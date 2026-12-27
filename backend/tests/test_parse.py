"""Runs the real PDF models, so the first run downloads them."""

from pathlib import Path

import pytest

from app.ingest.chunk import chunk
from app.ingest.parse import count_pages, parse
from app.ingest.validate import RejectedFile

SAMPLES = Path(__file__).resolve().parents[2] / "sample_docs"


def test_tables_and_positions_survive():
    chunks = chunk(parse(SAMPLES / "expense-policy.pdf"))
    limits = next(c for c in chunks if "EXP-204" in c.text)
    assert limits.heading_path == "Limits and expense codes"
    assert "| EXP-204 | Meals while travelling | 45 euros a day" in limits.text
    assert limits.page == 1
    assert all(0 <= b["x0"] < b["x1"] <= 1 and 0 <= b["y0"] < b["y1"] <= 1 for b in limits.boxes)


def test_scanned_pdf_is_read_with_ocr():
    text = " ".join(c.text for c in chunk(parse(SAMPLES / "visitor-policy.pdf")))
    assert "24 hours before the visit" in text


def test_damaged_pdf_is_rejected(tmp_path):
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"%PDF-1.7 nonsense")
    with pytest.raises(RejectedFile, match="damaged"):
        count_pages(broken)
