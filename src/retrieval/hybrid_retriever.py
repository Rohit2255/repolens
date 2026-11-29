import re

from rank_bm25 import BM25Okapi

from src.indexing.vector_store import search as vector_search

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "do", "does", "did",
    "how", "what", "where", "which", "who", "why", "when", "this", "that",
    "these", "those", "of", "in", "on", "to", "for", "and", "or", "it",
    "i", "me", "my", "we", "you", "can", "would", "should", "library",
}

RRF_K = 60  # standard constant for Reciprocal Rank Fusion


def tokenize(text: str) -> list[str]:
    """Split code/text into lowercase words. Handles snake_case and camelCase."""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    tokens = re.findall(r"[A-Za-z0-9]+", text.lower())
    return [t for t in tokens if t not in STOPWORDS]


def _key(chunk: dict) -> tuple:
    return (chunk["file_path"], chunk["start_line"], chunk["end_line"])


class HybridRetriever:
    def __init__(self, repo_name: str, chunks: list[dict]):
        self.repo_name = repo_name
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in chunks])

    def keyword_search(self, query: str, pool: int) -> list[dict]:
        scores = self.bm25.get_scores(tokenize(query))
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        return [self.chunks[i] for i in order[:pool] if scores[i] > 0]

    def search(self, query: str, k: int = 5, pool: int = 20) -> list[dict]:
        pool = min(pool, len(self.chunks))
        keyword_hits = self.keyword_search(query, pool)
        vector_hits = vector_search(self.repo_name, query, k=pool)

        fused = {}
        by_key = {}
        for hits in (keyword_hits, vector_hits):
            for rank, chunk in enumerate(hits):
                key = _key(chunk)
                by_key.setdefault(key, chunk)
                fused[key] = fused.get(key, 0.0) + 1.0 / (RRF_K + rank + 1)

        top = sorted(fused, key=fused.get, reverse=True)[:k]
        results = []
        for key in top:
            chunk = dict(by_key[key])
            chunk["score"] = round(fused[key], 4)
            results.append(chunk)
        return results