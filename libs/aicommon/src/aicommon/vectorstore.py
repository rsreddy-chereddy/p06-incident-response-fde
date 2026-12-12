"""Thin Qdrant helper used by the RAG projects (works with Qdrant Cloud, self-hosted, or ':memory:')."""
from __future__ import annotations

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings


def get_qdrant_store(embeddings: Embeddings, collection: str, url: str = ":memory:",
                     api_key: str | None = None, docs: list[Document] | None = None):
    from langchain_qdrant import QdrantVectorStore
    from qdrant_client import QdrantClient
    from qdrant_client.models import Distance, VectorParams

    client = QdrantClient(location=":memory:") if url == ":memory:" else QdrantClient(url=url, api_key=api_key)
    if not client.collection_exists(collection):
        dim = len(embeddings.embed_query("dimension probe"))
        client.create_collection(collection, vectors_config=VectorParams(size=dim, distance=Distance.COSINE))
    store = QdrantVectorStore(client=client, collection_name=collection, embedding=embeddings)
    if docs:
        store.add_documents(docs)
    return store


def rerank(query: str, docs: list[Document], top_n: int = 4) -> list[Document]:
    """Re-rank with FlashRank (small local cross-encoder). Falls back to keyword overlap if unavailable."""
    if not docs:
        return []
    try:
        from flashrank import Ranker, RerankRequest
        ranker = _ranker()
        passages = [{"id": i, "text": d.page_content} for i, d in enumerate(docs)]
        results = ranker.rerank(RerankRequest(query=query, passages=passages))
        return [docs[r["id"]] for r in results[:top_n]]
    except Exception:
        q = set(query.lower().split())
        return sorted(docs, key=lambda d: -len(q & set(d.page_content.lower().split())))[:top_n]


_RANKER = None


def _ranker():
    global _RANKER
    if _RANKER is None:
        from flashrank import Ranker
        _RANKER = Ranker(model_name="ms-marco-MiniLM-L-12-v2")
    return _RANKER
