from pathlib import Path

from backend.services.chunking_service import chunk_text
from backend.services.embedding_service import generate_embeddings
from backend.services.vector_store import create_faiss_index, save_faiss_index
from backend.services.storage_service import save_chunks


VECTORSTORE_DIR = Path("data/vectorstore")


def index_document(
    text: str,
    document_id: str,
) -> int:
    """Create and persist a vector index for one document."""

    chunks = chunk_text(text)

    if not chunks:
        return 0

    document_dir = VECTORSTORE_DIR / document_id
    document_dir.mkdir(parents=True, exist_ok=True)

    index_path = document_dir / "document.index"
    chunks_path = document_dir / "chunks.json"

    embeddings = generate_embeddings(chunks)
    index = create_faiss_index(embeddings)

    save_faiss_index(index, str(index_path))
    save_chunks(chunks, str(chunks_path))

    return len(chunks)