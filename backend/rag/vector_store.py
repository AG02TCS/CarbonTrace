"""
vector_store.py — Lightweight Hybrid Vector Store (FAISS + Gemini Embeddings + SQLite Cache).

Provides semantic similarity scoring over CBAM regulatory chunks and tenant-isolated
uploaded document chunks without external vector DB infrastructure or extra cost.
Falls back cleanly to {} (lexical-only mode) if GEMINI_API_KEY or network is unavailable.
"""

import hashlib
import json
import ssl
import threading
import urllib.request
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple

import config

try:
    import faiss
    import numpy as np

    HAS_FAISS = True
except Exception:
    faiss = None
    np = None
    HAS_FAISS = False

EMBED_MODEL = "gemini-embedding-001"
EMBED_DIM = 768
_MAX_QUERY_VEC_CACHE = 256

_LOCK = threading.RLock()
_CHUNK_VEC_CACHE: Dict[Tuple[str, str], Tuple[str, "np.ndarray"]] = {}
_QUERY_VEC_CACHE: OrderedDict[str, "np.ndarray"] = OrderedDict()


def _ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    if not config.SSL_VERIFY:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _chunk_text(chunk: Dict[str, Any]) -> str:
    """Builds canonical embedding text from a chunk dict."""
    parts = [
        chunk.get("article", ""),
        chunk.get("title", ""),
        chunk.get("content", ""),
    ]
    tags = chunk.get("entity_tags") or []
    if tags:
        parts.append("Tags: " + ", ".join(str(t) for t in tags))
    return "\n".join(p for p in parts if p).strip()


def _content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()


def _normalize(vec: "np.ndarray") -> "np.ndarray":
    arr = np.asarray(vec, dtype="float32")
    norm = float(np.linalg.norm(arr))
    if norm > 0.0:
        arr = arr / norm
    return arr


def _embed_query_remote(query: str) -> Optional["np.ndarray"]:
    api_key = config.GEMINI_API_KEY
    if not HAS_FAISS or not api_key or api_key == "your_gemini_api_key_here":
        return None

    q_norm = query.strip().lower()
    with _LOCK:
        cached = _QUERY_VEC_CACHE.get(q_norm)
        if cached is not None:
            _QUERY_VEC_CACHE.move_to_end(q_norm)
            return cached

    try:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{EMBED_MODEL}:embedContent?key={api_key}"
        )
        payload = json.dumps({
            "model": f"models/{EMBED_MODEL}",
            "content": {"parts": [{"text": query}]},
            "taskType": "RETRIEVAL_QUERY",
            "outputDimensionality": EMBED_DIM,
        }).encode("utf-8")
        req = urllib.request.Request(
            url, data=payload, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, context=_ssl_context(), timeout=4.5) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
            values = data.get("embedding", {}).get("values")
            if not values:
                return None
            vec = _normalize(np.array(values, dtype="float32"))
            with _LOCK:
                _QUERY_VEC_CACHE[q_norm] = vec
                _QUERY_VEC_CACHE.move_to_end(q_norm)
                while len(_QUERY_VEC_CACHE) > _MAX_QUERY_VEC_CACHE:
                    _QUERY_VEC_CACHE.popitem(last=False)
            return vec
    except Exception:
        return None


def _embed_documents_remote(texts: List[str]) -> Optional[List["np.ndarray"]]:
    api_key = config.GEMINI_API_KEY
    if not HAS_FAISS or not texts or not api_key or api_key == "your_gemini_api_key_here":
        return None

    results: List["np.ndarray"] = []
    # Batch in groups of 50 to keep payloads compact
    for start in range(0, len(texts), 50):
        batch = texts[start:start + 50]
        try:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{EMBED_MODEL}:batchEmbedContents?key={api_key}"
            )
            requests_payload = [
                {
                    "model": f"models/{EMBED_MODEL}",
                    "content": {"parts": [{"text": t}]},
                    "taskType": "RETRIEVAL_DOCUMENT",
                    "outputDimensionality": EMBED_DIM,
                }
                for t in batch
            ]
            payload = json.dumps({"requests": requests_payload}).encode("utf-8")
            req = urllib.request.Request(
                url, data=payload, headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, context=_ssl_context(), timeout=8.0) as resp:
                if resp.status != 200:
                    return None
                data = json.loads(resp.read().decode("utf-8"))
                embeddings = data.get("embeddings", [])
                if len(embeddings) != len(batch):
                    return None
                for emb in embeddings:
                    vals = emb.get("values")
                    if not vals:
                        return None
                    results.append(_normalize(np.array(vals, dtype="float32")))
        except Exception:
            return None

    return results


def _ensure_chunk_embeddings(
    candidate_chunks: List[Dict[str, Any]], org_id: Optional[str]
) -> Dict[str, "np.ndarray"]:
    """Returns {chunk_id: normalized_vector} for all candidate chunks that can be embedded."""
    if not HAS_FAISS or not candidate_chunks:
        return {}

    org_scope = org_id or "global"
    scopes = ["global"] if org_scope == "global" else ["global", org_scope]

    # 1. Load any persisted vectors from SQLite for chunks not yet in memory
    try:
        from database import db_get_rag_embeddings, db_save_rag_embeddings_batch
        has_db = True
    except Exception:
        has_db = False

    if has_db:
        with _LOCK:
            missing_in_mem = any(
                (c["id"], "global" if not c.get("package_id") else org_scope) not in _CHUNK_VEC_CACHE
                for c in candidate_chunks
            )
        if missing_in_mem:
            try:
                rows = db_get_rag_embeddings(scopes, EMBED_MODEL)
                with _LOCK:
                    for key, (chash, blob, dim) in rows.items():
                        if key not in _CHUNK_VEC_CACHE and dim == EMBED_DIM:
                            vec = np.frombuffer(blob, dtype="float32").copy()
                            if vec.shape[0] == EMBED_DIM:
                                _CHUNK_VEC_CACHE[key] = (chash, _normalize(vec))
            except Exception:
                pass

    # 2. Identify chunks needing fresh embedding
    vectors_by_id: Dict[str, "np.ndarray"] = {}
    to_embed: List[Tuple[str, str, str, str]] = []  # (chunk_id, scope, chash, text)

    with _LOCK:
        for chunk in candidate_chunks:
            cid = chunk["id"]
            scope = "global" if not chunk.get("package_id") else org_scope
            text = _chunk_text(chunk)
            chash = _content_hash(text)
            cached = _CHUNK_VEC_CACHE.get((cid, scope))
            if cached is not None and cached[0] == chash:
                vectors_by_id[cid] = cached[1]
            else:
                to_embed.append((cid, scope, chash, text))

    # 3. Batch-embed missing chunks and persist to SQLite + memory
    if to_embed:
        embedded = _embed_documents_remote([item[3] for item in to_embed])
        if embedded:
            db_records = []
            with _LOCK:
                for (cid, scope, chash, _), vec in zip(to_embed, embedded):
                    _CHUNK_VEC_CACHE[(cid, scope)] = (chash, vec)
                    vectors_by_id[cid] = vec
                    db_records.append((cid, scope, chash, EMBED_MODEL, vec.tobytes(), EMBED_DIM))
            if has_db and db_records:
                try:
                    db_save_rag_embeddings_batch(db_records)
                except Exception:
                    pass

    return vectors_by_id


class HybridVectorStore:
    """FAISS-backed cosine similarity search for hybrid RAG retrieval."""

    @staticmethod
    def semantic_search(
        query: str,
        candidate_chunks: List[Dict[str, Any]],
        org_id: Optional[str] = None,
        top_k: int = 8,
    ) -> Dict[str, float]:
        """
        Returns {chunk_id: cosine_similarity (0.0..1.0)} using FAISS IndexFlatIP.
        Returns {} if FAISS or Gemini embeddings are unavailable.
        """
        if not HAS_FAISS or not query.strip() or not candidate_chunks:
            return {}

        q_vec = _embed_query_remote(query)
        if q_vec is None:
            return {}

        chunk_vecs = _ensure_chunk_embeddings(candidate_chunks, org_id)
        if not chunk_vecs:
            return {}

        ordered_ids = [c["id"] for c in candidate_chunks if c["id"] in chunk_vecs]
        if not ordered_ids:
            return {}

        matrix = np.vstack([chunk_vecs[cid] for cid in ordered_ids]).astype("float32")
        index = faiss.IndexFlatIP(EMBED_DIM)
        index.add(matrix)

        k = min(top_k, len(ordered_ids))
        scores, indices = index.search(q_vec.reshape(1, EMBED_DIM), k)

        sims: Dict[str, float] = {}
        for idx, score in zip(indices[0], scores[0]):
            if 0 <= idx < len(ordered_ids):
                sims[ordered_ids[idx]] = max(0.0, float(score))
        return sims
