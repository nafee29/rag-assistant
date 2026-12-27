from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(ROOT / ".env", ".env"), extra="ignore")

    # The website signs people in. Its keys are fetched from auth_url; the other two must
    # match what it writes into each token.
    auth_url: str = "http://localhost:3000"
    auth_issuer: str = "rag-assistant-web"
    auth_audience: str = "rag-assistant-api"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/postgres"
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: SecretStr | None = None
    qdrant_collection: str = "chunks"
    storage_dir: Path = ROOT / "storage"
    sample_docs_dir: Path = ROOT / "sample_docs"

    gemini_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")

    # Models live in settings, not code: providers retire them without much warning.
    # Tried in order until one answers.
    answer_models: list[str] = [
        "gemini/gemini-3.8-flash",
        "gemini/gemini-3.5-flash-lite",
        "gemini/gemini-3.1-flash-lite",  # Has a free daily limit of its own.
        "groq/openai/gpt-oss-120b",
    ]
    rewrite_models: list[str] = [
        "gemini/gemini-3.5-flash-lite",
        "gemini/gemini-3.1-flash-lite",
        "groq/openai/gpt-oss-120b",
    ]
    # How long to wait for the first word before trying the next model. The last model gets
    # longer, because after it there is nothing left to try.
    first_token_timeout_s: float = 3.0
    last_model_timeout_s: float = 8.0
    model_cooldown_s: float = 60.0  # Doubles with each failure in a row, up to the maximum.
    model_cooldown_max_s: float = 1800.0

    embedding_model: str = "gemini-embedding-2"
    embedding_dimensions: int = 1536
    embedding_batch_size: int = 50

    max_upload_mb: int = 25
    max_pages: int = 300
    parse_timeout_s: float = 120.0
    # Chunks stay well under 512 tokens so a cross-encoder reranker can read
    # the question and the whole chunk together.
    chunk_max_tokens: int = 400
    chunk_tokenizer: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    context_chunks: int = 6
    # Search takes this many candidates by meaning and by keyword, joins the two lists,
    # and lets the reranker put the best ones first.
    search_candidates: int = 12
    keyword_search: bool = True
    # Empty turns reranking off.
    reranker_model: str = "Alibaba-NLP/gte-reranker-modernbert-base"
    max_question_chars: int = 2000

    questions_per_day: int = 100
    guest_questions_per_day: int = 10
    all_guests_questions_per_day: int = 100
    files_per_user: int = 50
    # For everyone together, so that uploads cannot fill the disk.
    max_total_upload_mb: int = 5000


@lru_cache
def get_settings() -> Settings:
    return Settings()
