"""Naive bag-of-words vector RAG baseline (no paid embeddings)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


@dataclass
class VectorAnswer:
    answer: str
    retrieved_chunks: list[str] = field(default_factory=list)
    scores: list[float] = field(default_factory=list)
    method: str = "naive-vector-rag"


_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")


def _chunk_markdown(text: str, source: str) -> list[tuple[str, str]]:
    parts = [p.strip() for p in _SENTENCE_SPLIT.split(text) if p.strip()]
    chunks: list[tuple[str, str]] = []
    buf: list[str] = []
    for part in parts:
        buf.append(part)
        if sum(len(x) for x in buf) > 280:
            chunks.append((source, " ".join(buf)))
            buf = []
    if buf:
        chunks.append((source, " ".join(buf)))
    return chunks


class NaiveVectorRAG:
    def __init__(self, docs: list[Path]):
        self.chunks: list[tuple[str, str]] = []
        for doc in docs:
            self.chunks.extend(_chunk_markdown(doc.read_text(encoding="utf-8"), doc.name))
        corpus = [c[1] for c in self.chunks]
        self.vectorizer = TfidfVectorizer(stop_words="english")
        self.matrix = self.vectorizer.fit_transform(corpus) if corpus else None

    def query(self, question: str, *, k: int = 4) -> VectorAnswer:
        if self.matrix is None or not self.chunks:
            return VectorAnswer(answer="No documents indexed.", retrieved_chunks=[], scores=[])
        q = self.vectorizer.transform([question])
        sims = cosine_similarity(q, self.matrix)[0]
        idxs = sims.argsort()[::-1][:k]
        retrieved = []
        scores = []
        for i in idxs:
            retrieved.append(f"[{self.chunks[i][0]}] {self.chunks[i][1]}")
            scores.append(float(sims[i]))
        # Naive answer: concatenate top chunks (no LLM).
        answer = " ".join(self.chunks[i][1] for i in idxs[:2])
        if not answer:
            answer = "No relevant chunks retrieved."
        return VectorAnswer(answer=answer, retrieved_chunks=retrieved, scores=scores)
