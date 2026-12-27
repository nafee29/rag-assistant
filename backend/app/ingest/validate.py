import re
import unicodedata
from pathlib import PurePosixPath
from typing import BinaryIO


class RejectedFile(Exception):
    """The file cannot be accepted. The message is shown to the user."""


def read_pdf(file: BinaryIO, max_bytes: int) -> bytes:
    data = file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise RejectedFile(f"The file is larger than {max_bytes // 1024 // 1024} MB.")
    if not data:
        raise RejectedFile("The file is empty.")
    # Trust the contents, not the file name or the type the browser claims.
    if b"%PDF-" not in data[:1024]:
        raise RejectedFile("This file is not a PDF.")
    return data


def safe_filename(name: str | None) -> str:
    """A name fit for display. Files are stored under random IDs, never under this name."""
    name = PurePosixPath((name or "").replace("\\", "/")).name
    name = "".join(c for c in name if unicodedata.category(c)[0] != "C").strip()
    return name[-200:] or "document.pdf"


def title_from(filename: str) -> str:
    title = re.sub(r"[-_\s]+", " ", re.sub(r"\.pdf$", "", filename, flags=re.I)).strip()
    return title[:1].upper() + title[1:] or filename
