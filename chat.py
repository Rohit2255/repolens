import sys

from src.ingestion.repo_loader import clone_repo
from src.ingestion.file_filter import get_code_files
from src.ingestion.ast_chunker import chunk_any_file
from src.indexing.vector_store import index_chunks
from src.retrieval.hybrid_retriever import HybridRetriever
from src.retrieval.reranker import rerank
from src.analysis.onboarding import generate_onboarding
from src.llm.client import answer_question


def main():
    if len(sys.argv) < 2:
        print("Usage: python chat.py <github_repo_url>")
        return

    url = sys.argv[1]
    repo_path = clone_repo(url)
    repo_name = repo_path.replace("\\", "/").split("/")[-1]

    files = get_code_files(repo_path)
    chunks = [c for f in files for c in chunk_any_file(f, repo_path)]
    print(f"Found {len(files)} files, {len(chunks)} chunks. Indexing...")
    retriever = HybridRetriever(repo_name, chunks)
    print("\n" + "=" * 60)
    print("REPO OVERVIEW")
    print("=" * 60)
    print(generate_onboarding(repo_path))
    print("=" * 60)

    print("\nReady! Ask questions about the repo. Type 'exit' to quit.\n")
    while True:
        q = input("You: ").strip()
        if q.lower() in ("exit", "quit", "q"):
            break
        if not q:
            continue
        candidates = retriever.search(q, k=20)
        results = rerank(q, candidates, top_k=8)
        print("\nRepoLens:", answer_question(q, results), "\n")


if __name__ == "__main__":
    main()