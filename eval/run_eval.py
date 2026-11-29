import json
import os
import sys

# Let Python find the "src" package when running from the project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.ingestion.file_filter import get_code_files
from src.ingestion.chunker import chunk_file
from src.ingestion.ast_chunker import chunk_any_file
from src.indexing.vector_store import index_chunks, search
from src.retrieval.hybrid_retriever import HybridRetriever
from src.retrieval.reranker import rerank

REPO_PATH = "cloned_repos/requests"
QUESTIONS_FILE = "eval/questions.jsonl"
RESULTS_FILE = "eval/results/results.json"
TOP_K = 8

VERSIONS = [
    "1 baseline (40-line + vector)",
    "2 AST + vector",
    "3 AST + hybrid",
    "4 AST + hybrid + rerank",
]


def norm(path: str) -> str:
    return path.replace("\\", "/")


def first_hit_rank(results: list[dict], expected: set):
    """Rank (1-based) of the first result from an expected file, else None."""
    for i, r in enumerate(results, start=1):
        if norm(r["file_path"]) in expected:
            return i
    return None


def main():
    with open(QUESTIONS_FILE, "r", encoding="utf-8") as f:
        questions = [json.loads(line) for line in f if line.strip()]
    print(f"Loaded {len(questions)} questions")

    files = get_code_files(REPO_PATH)
    baseline_chunks = [c for fp in files for c in chunk_file(fp, REPO_PATH)]
    ast_chunks = [c for fp in files for c in chunk_any_file(fp, REPO_PATH)]
    print(f"{len(files)} files | baseline chunks: {len(baseline_chunks)} | AST chunks: {len(ast_chunks)}")

    print("Indexing both chunk sets...")
    index_chunks("eval_baseline", baseline_chunks)
    index_chunks("eval_ast", ast_chunks)
    retriever = HybridRetriever("eval_ast", ast_chunks)

    ranks = {v: [] for v in VERSIONS}
    details = []

    print("Running questions...\n")
    for n, item in enumerate(questions, start=1):
        q = item["question"]
        expected = {norm(p) for p in item["expected_files"]}

        candidates = retriever.search(q, k=20)
        runs = {
            VERSIONS[0]: search("eval_baseline", q, k=TOP_K),
            VERSIONS[1]: search("eval_ast", q, k=TOP_K),
            VERSIONS[2]: candidates[:TOP_K],
            VERSIONS[3]: rerank(q, candidates, top_k=TOP_K),
        }

        row = {}
        marks = []
        for v in VERSIONS:
            rank = first_hit_rank(runs[v], expected)
            ranks[v].append(rank)
            row[v] = rank
            marks.append(f"{rank}" if rank else "-")
        details.append({"question": q, "expected": sorted(expected), "ranks": row})

        print(f"Q{n:02d} | " + " | ".join(f"{m:>2}" for m in marks) + f" | {q[:55]}")

    print("\nColumns = rank of the first correct file in the top 8 ('-' means not found)")
    print("\n" + "=" * 62)
    print(f"{'Version':<32}{'Hit@8':>10}{'MRR':>10}")
    print("=" * 62)

    summary = {}
    for v in VERSIONS:
        r = ranks[v]
        hits = sum(1 for x in r if x)
        mrr = sum(1 / x for x in r if x) / len(r)
        summary[v] = {"hit_rate": round(hits / len(r), 3), "mrr": round(mrr, 3)}
        print(f"{v:<32}{hits}/{len(r)} ({hits / len(r):.0%}){mrr:>8.2f}")
    print("=" * 62)

    os.makedirs(os.path.dirname(RESULTS_FILE), exist_ok=True)
    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "questions": details}, f, indent=2)
    print(f"\nSaved details to {RESULTS_FILE}")


if __name__ == "__main__":
    main()