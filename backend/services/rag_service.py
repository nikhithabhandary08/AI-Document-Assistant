from pathlib import Path

from backend.services.chunking_service import chunk_text
from backend.services.embedding_service import generate_embeddings
from backend.services.vector_store import (
    create_faiss_index,
    search_faiss_index,
    load_faiss_index,
)
from backend.services.storage_service import load_chunks


VECTORSTORE_DIR = Path("data/vectorstore")


def retrieve_relevant_chunks(
    text: str,
    query: str,
    top_k: int = 3,
) -> list[str]:
    """Retrieve the most relevant chunks from text."""

    chunks = chunk_text(text)

    if not chunks:
        return []

    embeddings = generate_embeddings(chunks)
    index = create_faiss_index(embeddings)

    query_embedding = generate_embeddings([query])[0]

    return search_faiss_index(
        index,
        query_embedding,
        chunks,
        top_k=top_k,
    )


def retrieve_from_saved_index(
    query: str,
    document_id: str,
    top_k: int = 3,
) -> list[str]:
    """Retrieve relevant chunks from one saved document index."""

    document_dir = VECTORSTORE_DIR / document_id

    index_path = document_dir / "document.index"
    chunks_path = document_dir / "chunks.json"

    if not index_path.exists() or not chunks_path.exists():
        return []

    index = load_faiss_index(str(index_path))
    chunks = load_chunks(str(chunks_path))

    if not chunks:
        return []

    query_embedding = generate_embeddings([query])[0]

    return search_faiss_index(
        index,
        query_embedding,
        chunks,
        top_k=top_k,
    )