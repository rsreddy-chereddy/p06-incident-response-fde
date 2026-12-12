"""One place to create chat models and embeddings, so every project can switch provider by env var."""
from __future__ import annotations

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

from .config import Settings, get_settings


def get_chat_model(settings: Settings | None = None, **overrides) -> BaseChatModel:
    s = settings or get_settings()
    model = overrides.pop("model", s.llm_model)
    temperature = overrides.pop("temperature", s.llm_temperature)

    if s.llm_provider == "vertex":
        from langchain_google_vertexai import ChatVertexAI
        return ChatVertexAI(model_name=model, temperature=temperature,
                            project=s.gcp_project, location=s.gcp_region, **overrides)
    if s.llm_provider == "databricks":
        from databricks_langchain import ChatDatabricks
        # On Databricks, `model` is the serving endpoint name (routed through Unity AI Gateway)
        return ChatDatabricks(endpoint=model, temperature=temperature, **overrides)

    from langchain_openai import ChatOpenAI
    if s.llm_provider == "litellm":
        return ChatOpenAI(model=model, temperature=temperature,
                          base_url=s.gateway_base_url, api_key=s.gateway_api_key or "sk-gateway",
                          **overrides)
    return ChatOpenAI(model=model, temperature=temperature, **overrides)


def get_embeddings(settings: Settings | None = None) -> Embeddings:
    s = settings or get_settings()
    if s.llm_provider == "vertex":
        from langchain_google_vertexai import VertexAIEmbeddings
        return VertexAIEmbeddings(model_name=s.embedding_model or "text-embedding-005",
                                  project=s.gcp_project, location=s.gcp_region)
    if s.llm_provider == "databricks":
        from databricks_langchain import DatabricksEmbeddings
        return DatabricksEmbeddings(endpoint=s.embedding_model or "databricks-gte-large-en")

    from langchain_openai import OpenAIEmbeddings
    if s.llm_provider == "litellm":
        return OpenAIEmbeddings(model=s.embedding_model, base_url=s.gateway_base_url,
                                api_key=s.gateway_api_key or "sk-gateway")
    return OpenAIEmbeddings(model=s.embedding_model)
