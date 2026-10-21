"""Démonstration RAG locale. Ne pas utiliser avec données professionnelles sensibles."""
from __future__ import annotations
import os
from pathlib import Path
from ollama import Client as OllamaClient
from qdrant_client import QdrantClient
from observability.tracing import traced

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE = ROOT / 'knowledge' / 'company'
QDRANT_URL = os.getenv('QDRANT_URL', 'http://127.0.0.1:6333')
OLLAMA_HOST = os.getenv('OLLAMA_HOST', 'http://127.0.0.1:11434')
EMBED_MODEL = os.getenv('EMBED_MODEL', 'nomic-embed-text')
COLLECTION = os.getenv('RAG_COLLECTION', 'demo_company_public')


def clients():
    return QdrantClient(url=QDRANT_URL, timeout=30), OllamaClient(host=OLLAMA_HOST, timeout=120)


def embed(ollama: OllamaClient, texts: list[str]) -> list[list[float]]:
    with traced('ollama.embed', {'openinference.span.kind': 'EMBEDDING',
                                'embedding.model_name': EMBED_MODEL}):
        r = ollama.embed(model=EMBED_MODEL, input=texts)
        v = r.embeddings
        if len(v) != len(texts):
            raise RuntimeError('Embeddings incomplets')
        return [[float(x) for x in row] for row in v]


def chunks(text: str, size: int = 900, overlap: int = 120):
    text = ' '.join(text.split())
    if not text:
        return
    start = 0
    while start < len(text):
        end = min(len(text), start + size)
        yield text[start:end]
        if end == len(text):
            break
        start = end - overlap
