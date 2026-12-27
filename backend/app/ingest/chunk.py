"""Structured document to chunks that follow headings and remember where they came from."""

import hashlib
from dataclasses import dataclass
from functools import lru_cache

from docling_core.transforms.chunker.hierarchical_chunker import (
    ChunkingDocSerializer,
    ChunkingSerializerProvider,
)
from docling_core.transforms.chunker.hybrid_chunker import HybridChunker
from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer
from docling_core.transforms.serializer.markdown import MarkdownTableSerializer
from docling_core.types.doc import DoclingDocument
from transformers import AutoTokenizer

from app.config import get_settings


@dataclass
class ParsedChunk:
    text: str
    heading_path: str
    page: int
    boxes: list[dict]
    token_count: int

    @property
    def embed_text(self) -> str:
        """What gets embedded: the headings give a short passage its context."""
        return f"{self.heading_path}\n{self.text}" if self.heading_path else self.text

    def content_hash(self, title: str) -> str:
        settings = get_settings()
        model = f"{settings.embedding_model}:{settings.embedding_dimensions}"
        return hashlib.sha256("\0".join([model, title, self.embed_text]).encode()).hexdigest()


class _MarkdownTables(ChunkingSerializerProvider):
    def get_serializer(self, doc: DoclingDocument) -> ChunkingDocSerializer:
        return ChunkingDocSerializer(doc=doc, table_serializer=MarkdownTableSerializer())


@lru_cache
def _tokenizer() -> HuggingFaceTokenizer:
    settings = get_settings()
    return HuggingFaceTokenizer(
        tokenizer=AutoTokenizer.from_pretrained(settings.chunk_tokenizer),
        max_tokens=settings.chunk_max_tokens,
    )


def chunk(doc: DoclingDocument) -> list[ParsedChunk]:
    # merge_peers joins small neighbours under the same heading; split tables repeat their header.
    chunker = HybridChunker(
        tokenizer=_tokenizer(),
        merge_peers=True,
        repeat_table_header=True,
        serializer_provider=_MarkdownTables(),
    )
    chunks = []
    for item in chunker.chunk(dl_doc=doc):
        text = item.text.strip()
        boxes = _boxes(item, doc)
        if text and boxes:
            chunks.append(
                ParsedChunk(
                    text=text,
                    heading_path=" > ".join(getattr(item.meta, "headings", None) or []),
                    page=boxes[0]["page"],
                    boxes=boxes,
                    token_count=_tokenizer().count_tokens(text),
                )
            )
    return chunks


def _boxes(item, doc: DoclingDocument) -> list[dict]:
    """Positions as fractions of the page from its top left, so any viewer can draw them."""
    boxes = []
    for doc_item in item.meta.doc_items:
        for prov in doc_item.prov:
            size = doc.pages[prov.page_no].size
            box = prov.bbox.to_top_left_origin(page_height=size.height)
            boxes.append(
                {
                    "page": prov.page_no,
                    "x0": round(box.l / size.width, 4),
                    "y0": round(box.t / size.height, 4),
                    "x1": round(box.r / size.width, 4),
                    "y1": round(box.b / size.height, 4),
                }
            )
    return boxes
