"""Load PDFs / text / markdown from a folder and split them into chunks with metadata."""
from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


def _read(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader  # optional dependency, installed by projects that ingest PDFs
        return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
    return path.read_text(encoding="utf-8", errors="ignore")


def load_and_chunk(folder: str | Path, chunk_size: int = 900, chunk_overlap: int = 150,
                   extra_metadata: dict | None = None) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    docs: list[Document] = []
    for path in sorted(Path(folder).rglob("*")):
        if path.suffix.lower() not in {".pdf", ".txt", ".md"}:
            continue
        text = _read(path)
        for i, chunk in enumerate(splitter.split_text(text)):
            meta = {"source": path.name, "chunk": i, **(extra_metadata or {})}
            docs.append(Document(page_content=chunk, metadata=meta))
    return docs
