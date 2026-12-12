"""Central settings read from environment variables or a .env file."""
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Which LLM backend to use: openai | vertex | databricks | litellm (any OpenAI-compatible gateway)
    llm_provider: Literal["openai", "vertex", "databricks", "litellm"] = "openai"
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.0
    embedding_model: str = "text-embedding-3-small"

    # OpenAI-compatible gateway (LiteLLM, Bifrost, Portkey, TensorZero all expose this shape)
    gateway_base_url: str | None = None
    gateway_api_key: str | None = None

    # GCP
    gcp_project: str | None = None
    gcp_region: str = "us-central1"

    # Vector store
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str | None = None
    qdrant_collection: str = "documents"

    # Observability
    langsmith_tracing: bool = False
    audit_log_path: str = "audit.log.jsonl"


@lru_cache
def get_settings() -> Settings:
    return Settings()
