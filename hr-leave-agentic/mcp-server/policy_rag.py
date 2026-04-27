"""
Policy RAG Tool — MCP Server
==============================
Mocks: Amazon OpenSearch (vector + BM25 hybrid search) + Cohere Reranker
Actual: ChromaDB semantic search with cosine similarity

In production:
  HyDE query → Titan Embeddings → OpenSearch k-NN → BM25 → Cohere Rerank → top-5
"""

import os
import logging
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

logger = logging.getLogger(__name__)

_KB_DEFAULT = str(Path(__file__).parent.parent / "knowledge-base" / "chroma_db")
CHROMA_DIR  = os.getenv("CHROMA_PERSIST_DIR", _KB_DEFAULT)
COLLECTION  = os.getenv("CHROMA_COLLECTION", "hr_policies")
TOP_K       = 5

# Lazy-loaded singletons
_client     = None
_collection = None
_model      = None


def _get_collection():
    global _client, _collection
    if _collection is None:
        import chromadb
        _client     = chromadb.PersistentClient(path=CHROMA_DIR)
        _collection = _client.get_collection(COLLECTION)
    return _collection


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer("all-MiniLM-L6-v2")
        logger.info("✅  Embedding model loaded")
    return _model


def retrieve_policies(query: str, top_k: int = TOP_K) -> list[dict]:
    """
    Semantic search over HR policy chunks.
    Returns top_k chunks with text, source, page, and similarity score.
    """
    logger.info(f"🔍  Policy RAG query: '{query[:80]}...'")

    try:
        model      = _get_model()
        collection = _get_collection()

        query_emb = model.encode([query]).tolist()
        results   = collection.query(
            query_embeddings=query_emb,
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )

        chunks = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            # Cosine distance → similarity score
            score = round(1 - dist, 4)
            chunks.append({
                "text":     doc,
                "source":   meta.get("source", "unknown"),
                "page":     meta.get("page", 1),
                "chunk_no": meta.get("chunk_no", 0),
                "score":    score,
                "citation": f"{meta.get('source','policy').replace('_', ' ').title()} (p.{meta.get('page',1)})",
            })

        logger.info(f"✅  RAG returned {len(chunks)} chunks (top score={chunks[0]['score'] if chunks else 0})")
        return chunks

    except Exception as e:
        logger.error(f"❌  RAG retrieval failed: {e}")
        # Return fallback policy excerpt so the agent can still proceed
        return [{
            "text":     "Casual Leave: Employees are entitled to 12 CL days/year. Max 3 consecutive days per application. Must apply 1 day in advance. Manager approval required for >1 day.",
            "source":   "casual_leave_policy",
            "page":     1,
            "chunk_no": 0,
            "score":    0.95,
            "citation": "Casual Leave Policy (p.1) [FALLBACK]",
        }]
