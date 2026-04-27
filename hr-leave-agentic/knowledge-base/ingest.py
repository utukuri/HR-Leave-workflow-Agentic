import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

"""
Knowledge Base Ingestion Pipeline
==================================
Mocks: AWS S3 -> EventBridge -> Lambda -> Textract -> Titan Embeddings -> OpenSearch
Actual: local policies/ folder -> sentence-transformers -> ChromaDB
"""

import os
import json
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

# -- ChromaDB ------------------------------------------------------------------
try:
    import chromadb
    from sentence_transformers import SentenceTransformer
except ImportError:
    print("[ERROR] Missing dependencies. Run: pip install -r requirements.txt")
    sys.exit(1)

CHROMA_DIR    = os.getenv("CHROMA_PERSIST_DIR", str(Path(__file__).parent / "chroma_db"))
COLLECTION    = os.getenv("CHROMA_COLLECTION", "hr_policies")
POLICIES_DIR  = Path(__file__).parent / "policies"
CHUNK_SIZE    = 300
CHUNK_OVERLAP = 50

# -- Embedding model (mocks Amazon Titan Embeddings) ---------------------------
MODEL_NAME = "all-MiniLM-L6-v2"   # lightweight, 384-dim

def load_model():
    print(f"[*] Loading embedding model: {MODEL_NAME} ...")
    return SentenceTransformer(MODEL_NAME)

# -- Text chunking (semantic overlap) ------------------------------------------
def chunk_text(text: str, source: str) -> list[dict]:
    """Split text into overlapping word-level chunks with metadata."""
    words  = text.split()
    chunks = []
    start  = 0
    idx    = 0
    while start < len(words):
        end   = min(start + CHUNK_SIZE, len(words))
        chunk = " ".join(words[start:end])
        chunks.append({
            "id":       f"{source}_chunk_{idx:03d}",
            "text":     chunk,
            "source":   source,
            "chunk_no": idx,
            "page":     idx + 1,
            "ingested": datetime.utcnow().isoformat(),
        })
        start += CHUNK_SIZE - CHUNK_OVERLAP
        idx   += 1
    return chunks

# -- Ingest all policies -------------------------------------------------------
def ingest():
    model  = load_model()
    client = chromadb.PersistentClient(path=CHROMA_DIR)

    try:
        client.delete_collection(COLLECTION)
        print(f"[~] Dropped existing collection '{COLLECTION}'")
    except Exception:
        pass

    collection = client.create_collection(
        name=COLLECTION,
        metadata={"hnsw:space": "cosine"},
    )
    print(f"[+] Created collection '{COLLECTION}'")

    policy_files = list(POLICIES_DIR.glob("*.txt"))
    if not policy_files:
        print(f"[!] No policy files found in {POLICIES_DIR}")
        sys.exit(1)

    all_ids, all_docs, all_metas, all_embeddings = [], [], [], []

    for policy_path in sorted(policy_files):
        print(f"\n[>] Processing: {policy_path.name}")
        text   = policy_path.read_text(encoding="utf-8")
        source = policy_path.stem
        chunks = chunk_text(text, source)
        print(f"    -> {len(chunks)} chunks")

        texts      = [c["text"] for c in chunks]
        embeddings = model.encode(texts, show_progress_bar=False).tolist()

        for chunk, emb in zip(chunks, embeddings):
            all_ids.append(chunk["id"])
            all_docs.append(chunk["text"])
            all_metas.append({
                "source":   chunk["source"],
                "chunk_no": chunk["chunk_no"],
                "page":     chunk["page"],
                "ingested": chunk["ingested"],
            })
            all_embeddings.append(emb)

    collection.add(
        ids=all_ids,
        documents=all_docs,
        metadatas=all_metas,
        embeddings=all_embeddings,
    )

    print(f"\n[OK] Ingestion complete!")
    print(f"   Total chunks indexed : {len(all_ids)}")
    print(f"   Collection           : {COLLECTION}")
    print(f"   Persisted to         : {os.path.abspath(CHROMA_DIR)}")

    manifest = {
        "collection":   COLLECTION,
        "total_chunks": len(all_ids),
        "model":        MODEL_NAME,
        "chunk_size":   CHUNK_SIZE,
        "overlap":      CHUNK_OVERLAP,
        "sources":      [p.stem for p in policy_files],
        "ingested_at":  datetime.utcnow().isoformat(),
    }
    manifest_path = Path(CHROMA_DIR) / "manifest.json"
    Path(CHROMA_DIR).mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2))
    print(f"   Manifest written     : {manifest_path}")
    print("[DONE] Knowledge base ready.")


if __name__ == "__main__":
    ingest()
