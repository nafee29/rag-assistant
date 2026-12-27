"""PDF to structured document, with OCR for pages that are images."""

import logging
from functools import lru_cache
from pathlib import Path

import pypdfium2 as pdfium
from docling.datamodel.base_models import ConversionStatus, InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions, RapidOcrOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling_core.types.doc import DoclingDocument

from app.config import get_settings
from app.ingest.validate import RejectedFile

log = logging.getLogger(__name__)


@lru_cache
def _converter() -> DocumentConverter:
    options = PdfPipelineOptions(
        do_ocr=True,
        ocr_options=RapidOcrOptions(lang=["en"]),
        do_table_structure=True,
        document_timeout=get_settings().parse_timeout_s,
    )
    return DocumentConverter(
        allowed_formats=[InputFormat.PDF],
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)},
    )


def count_pages(path: Path) -> int:
    try:
        with pdfium.PdfDocument(path) as pdf:
            pages = len(pdf)
    except pdfium.PdfiumError as error:
        raise RejectedFile("This PDF is damaged or password-protected.") from error
    limit = get_settings().max_pages
    if pages > limit:
        raise RejectedFile(f"This PDF has {pages} pages. The limit is {limit}.")
    return pages


def parse(path: Path) -> DoclingDocument:
    result = _converter().convert(path, raises_on_error=False)
    # A partial result means missing pages, and answers must not silently rely on those.
    if result.status != ConversionStatus.SUCCESS:
        log.error("Docling returned %s: %s", result.status, result.errors)
        raise RejectedFile("This PDF could not be read completely.")
    return result.document
