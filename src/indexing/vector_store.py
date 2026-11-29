import re
import chromadb

DB_PATH = "chroma_db"


def _collection_name(repo_name: str) -> str:
    """Chroma only allows letters, digits, dots, dashes and underscores."""
    return re.sub(r"[^a-zA-Z0-9._-]", "_", repo_name)[:100]


def index_chunks(repo_name: str, chunks: list[dict]) -> int:
    """Store chunks in ChromaDB. Re-indexing the same repo replaces the old data."""
    client = chromadb.PersistentClient(path=DB_PATH)
    name = _collection_name(repo_name)

    try:
        client.delete_collection(name)
    except Exception:
        pass

    collection = client.create_collection(name)

    batch = 100
    for i in range(0, len(chunks), batch):
        part = chunks[i:i + batch]
        collection.add(
            ids=[f"chunk_{i + j}" for j in range(len(part))],
            documents=[c["text"] for c in part],
            metadatas=[
                {
                    "file_path": c["file_path"],
                    "start_line": c["start_line"],
                    "end_line": c["end_line"],
                    "symbol": c.get("symbol", ""),
                }
                for c in part
            ],
        )
    return len(chunks)


def search(repo_name: str, query: str, k: int = 5) -> list[dict]:
    """Return the top-k chunks most similar to the query."""
    client = chromadb.PersistentClient(path=DB_PATH)
    collection = client.get_collection(_collection_name(repo_name))
    res = collection.query(query_texts=[query], n_results=k)

    results = []
    for doc, meta, dist in zip(
        res["documents"][0], res["metadatas"][0], res["distances"][0]
    ):
        results.append({"text": doc, "distance": dist, **meta})
    return results