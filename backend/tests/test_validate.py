import io

import pytest

from app.ingest.validate import RejectedFile, read_pdf, safe_filename, title_from


@pytest.mark.parametrize(
    ("data", "message"),
    [(b"", "empty"), (b"MZ not a pdf", "not a PDF"), (b"%PDF-" + b"x" * 100, "larger")],
)
def test_bad_files_are_rejected(data, message):
    with pytest.raises(RejectedFile, match=message):
        read_pdf(io.BytesIO(data), max_bytes=50)


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("../../etc/passwd", "passwd"),
        ("C:\\Users\\me\\report.pdf", "report.pdf"),
        ("a\x00b\u202e.pdf", "ab.pdf"),
        ("", "document.pdf"),
        (None, "document.pdf"),
    ],
)
def test_filenames_are_made_safe(given, expected):
    assert safe_filename(given) == expected


def test_title_comes_from_filename():
    assert title_from("Leave_policy  2025.PDF") == "Leave policy 2025"
