"""
Tiny, robust local vector store (replaces ChromaDB, which had HNSW load bugs).

Same embeddings (ONNX MiniLM via chromadb's DefaultEmbeddingFunction), stored as a
flat numpy matrix. Brute-force cosine search — instant for thousands of chunks.

Files (in pipeline/output/store/): vectors.npy, docs.json, metas.json
"""
import json, os
import numpy as np
from chromadb.utils import embedding_functions

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = os.path.join(ROOT, "pipeline", "output", "store")
_embed = embedding_functions.DefaultEmbeddingFunction()


def embed(texts):
    v = np.asarray(_embed(list(texts)), dtype=np.float32)
    v /= (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)
    return v


class Builder:
    def __init__(self):
        self.docs, self.metas = [], []

    def add(self, doc, meta):
        self.docs.append(doc); self.metas.append(meta)

    def save(self):
        os.makedirs(STORE, exist_ok=True)
        vecs = embed(self.docs) if self.docs else np.zeros((0, 384), np.float32)
        np.save(os.path.join(STORE, "vectors.npy"), vecs)
        json.dump(self.docs, open(os.path.join(STORE, "docs.json"), "w", encoding="utf-8"), ensure_ascii=False)
        json.dump(self.metas, open(os.path.join(STORE, "metas.json"), "w", encoding="utf-8"), ensure_ascii=False)
        return len(self.docs)


class Store:
    def __init__(self):
        self.vecs = np.load(os.path.join(STORE, "vectors.npy"))
        self.docs = json.load(open(os.path.join(STORE, "docs.json"), encoding="utf-8"))
        self.metas = json.load(open(os.path.join(STORE, "metas.json"), encoding="utf-8"))

    def query(self, text, k=5, where=None):
        q = embed([text])[0]
        sims = self.vecs @ q
        order = np.argsort(-sims)
        out = []
        for i in order:
            m = self.metas[i]
            if where and any(m.get(kk) != vv for kk, vv in where.items()):
                continue
            out.append((self.docs[i], m, float(1 - sims[i])))  # distance = 1 - cosine
            if len(out) >= k:
                break
        return out
