from __future__ import annotations

import logging

import chromadb
from chromadb.errors import NotFoundError

from qa_agent.config import settings
from qa_agent.embeddings import embed_texts

logger = logging.getLogger(__name__)

_client: chromadb.PersistentClient | None = None


def _get_collection() -> chromadb.Collection:
    """Return (or create) the persistent ChromaDB collection."""
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=settings.chroma_path)
    return _client.get_or_create_collection(
        name=settings.chroma_collection,
        metadata={"hnsw:space": settings.hnsw_space},
    )


def add_chunks(chunks: list[dict], *, replace: bool = False) -> None:
    """Embed and store a list of chunk dicts in the vector store.

    Args:
        chunks: Chunk dicts from chunker.chunk_texts, each with keys
            text, source_doc, page, chunk_index, chunk_id.
        replace: Replace the collection after embedding and metadata preparation.
            A storage failure after reset is not atomic and can lose the corpus.
    """
    if not chunks:
        if replace:
            raise ValueError("Cannot replace the collection with empty chunks")
        logger.debug("vector_store_add_skipped reason=empty_chunks")
        return

    texts = [c["text"] for c in chunks]
    vectors = embed_texts(texts)
    ids = [c["chunk_id"] for c in chunks]
    metadatas = [
        {
            "source_doc": c["source_doc"],
            "page": c["page"],
            "chunk_index": c["chunk_index"],
        }
        for c in chunks
    ]

    if replace:
        reset_collection()
    collection = _get_collection()
    collection.add(documents=texts, embeddings=vectors, ids=ids, metadatas=metadatas)

    logger.info(
        f"vector_store_updated collection={settings.chroma_collection} "
        f"count={len(chunks)}"
    )


def reset_collection() -> None:
    """Delete the collection and clear the cached client so the next
    call to _get_collection recreates both fresh.
    """
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=settings.chroma_path)
    try:
        _client.delete_collection(settings.chroma_collection)
    except NotFoundError:
        # Collection doesn't exist yet; that's fine on first ingest.
        pass
    _client = None
    logger.info(f"collection_reset name={settings.chroma_collection}")


def query(question: str, top_k: int | None = None) -> list[dict]:
    """Retrieve the most relevant chunks for a question.

    Args:
        question: The user's question string.
        top_k: Number of results to return; defaults to config value.

    Returns:
        List of dicts with keys: text, score, source_doc, page,
        chunk_index, chunk_id.
    """
    k = top_k or settings.top_k
    collection = _get_collection()
    question_vec = embed_texts([question])[0]

    results = collection.query(
        query_embeddings=[question_vec],
        n_results=k,
        include=["documents", "distances", "metadatas"],
    )

    docs = results["documents"][0] if results["documents"] else []
    distances = results["distances"][0] if results["distances"] else []
    metadatas = results["metadatas"][0] if results["metadatas"] else []
    ids = results["ids"][0] if results["ids"] else []

    # ChromaDB cosine distance: similarity = 1 - distance
    hits = [
        {
            "text": doc,
            "score": round(1.0 - dist, 4),
            "source_doc": meta.get("source_doc", ""),
            "page": meta.get("page", 0),
            "chunk_index": meta.get("chunk_index", 0),
            "chunk_id": doc_id,
        }
        for doc, dist, meta, doc_id in zip(docs, distances, metadatas, ids)
    ]

    scores = [h["score"] for h in hits]
    logger.info(f"retrieved top_k={k} scores={scores}")
    return hits


def collection_count() -> int:
    """Return the number of documents in the collection."""
    return _get_collection().count()
