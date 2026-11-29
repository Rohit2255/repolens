from fastembed.rerank.cross_encoder import TextCrossEncoder

MODEL_NAME = "Xenova/ms-marco-MiniLM-L-6-v2"

_model = None


def _get_model():
    """Load the reranker once and reuse it."""
    global _model
    if _model is None:
        _model = TextCrossEncoder(model_name=MODEL_NAME)
    return _model


def rerank(query: str, chunks: list[dict], top_k: int = 8) -> list[dict]:
    """Score each chunk against the query and return the best top_k."""
    if not chunks:
        return []

    model = _get_model()
    scores = list(model.rerank(query, [c["text"] for c in chunks]))

    ranked = sorted(zip(scores, chunks), key=lambda pair: pair[0], reverse=True)

    results = []
    for score, chunk in ranked[:top_k]:
        item = dict(chunk)
        item["rerank_score"] = round(float(score), 3)
        results.append(item)
    return results
