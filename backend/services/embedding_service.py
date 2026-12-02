
model = None


def get_model():
    """Load the embedding model only when required."""
    global model

    if model is None:
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer("all-MiniLM-L6-v2")

    return model


def generate_embeddings(chunks: list[str]) -> list[list[float]]:
    """Generate embeddings for a list of text chunks."""

    if not chunks:
        return []

    embedding_model = get_model()

    embeddings = embedding_model.encode(chunks)

    return embeddings.tolist()
