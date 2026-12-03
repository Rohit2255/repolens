---
title: RepoLens
emoji: 🧭
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 8501
pinned: false
short_description: Understand any GitHub repo, with cited answers
---
# RepoLens

Chat with any public GitHub repository. Paste a repo URL and RepoLens writes an onboarding guide for it, then answers questions about the code with file paths and line numbers as citations.

I built it because I get lost when I open an unfamiliar repo: what does it do, where does it start, which file should I read first?

![RepoLens demo](docs/demo.png)

## Features

- **Onboarding guide:** what the project does, tech stack, folder map, entry points, setup steps, and a suggested reading order
- **Cited answers:** every answer points to the exact file and line range it came from
- **Code-aware chunking:** Python files are split by function and method using tree-sitter, so one chunk is one complete function
- **Hybrid retrieval:** BM25 keyword search plus vector search, merged with Reciprocal Rank Fusion
- **Reranking:** a cross-encoder rescores the top 20 candidates and keeps the best 8
- **Source viewer:** the Streamlit app shows the retrieved code under every answer
- **Retrieval evaluation:** a 20-question benchmark that compares each pipeline stage

## How it works

```
GitHub URL
   |
Clone  ->  Filter files  ->  Chunk (tree-sitter for .py, line-based for the rest)
   |
Index:  ChromaDB (vectors)  +  BM25 (keywords)
   |
Question -> Hybrid search (top 20) -> Cross-encoder rerank (top 8) -> LLM answer with citations
```

## Results

I benchmarked retrieval on [psf/requests](https://github.com/psf/requests) (65 files) with 20 questions. Each question has a hand-labelled "correct file". **Hit@8** is the share of questions where a correct file appears in the top 8 chunks. **MRR** rewards ranking the correct file higher.

| Pipeline | Hit@8 | MRR |
|---|---|---|
| 1. Baseline: 40-line chunks + vector search | 17/20 (85%) | 0.61 |
| 2. Function-level chunks (AST) + vector search | 19/20 (95%) | 0.68 |
| 3. AST + hybrid (BM25 + vector) | 18/20 (90%) | 0.62 |
| 4. AST + hybrid + rerank | 19/20 (95%) | **0.76** |

What I learned:

- Function-level chunking gave the biggest jump in hit rate.
- Hybrid search alone did not help on average. It fixed some questions (for example retries) but pushed down others, because BM25 over-weights exact words.
- The reranker recovered those losses and gave the best MRR.
- The reranker also introduced a regression: "Which exceptions can requests raise?" no longer finds `exceptions.py`. Short exception classes score low with this general-purpose reranker.

Caveats: 20 questions is a small sample, so a one-question difference in Hit@8 is not meaningful. Labels are file-level and hand-written. This measures retrieval only, not the quality of the final LLM answer.

## Tech stack

Python 3.12, GitPython, tree-sitter, ChromaDB, rank-bm25, fastembed (cross-encoder reranker), Groq API (`openai/gpt-oss-120b`), Streamlit.

## Setup

```bash
git clone https://github.com/Rohit2255/repolens.git
cd repolens

python -m venv venv
# Windows:  venv\Scripts\activate
# Mac/Linux: source venv/bin/activate

pip install -r requirements.txt
```

Create a `.env` file in the project root:

```
GROQ_API_KEY=your_key_here
```

Get a free key at [console.groq.com](https://console.groq.com). On first run, an embedding model (~80 MB) and a reranker model (~90 MB) are downloaded once.

## Usage

**Web app:**

```bash
streamlit run app/streamlit_app.py
```

Paste a GitHub URL in the sidebar, click **Index repo**, read the overview, then ask questions.

**Terminal:**

```bash
python chat.py https://github.com/psf/requests
```

**Run the retrieval benchmark** (needs `cloned_repos/requests`, which `chat.py` creates):

```bash
python eval/run_eval.py
```

## Project structure

```
repolens/
├── app/streamlit_app.py        # web UI
├── chat.py                     # terminal chat
├── eval/                       # benchmark questions and runner
├── src/
│   ├── ingestion/              # clone, file filter, chunkers
│   ├── indexing/               # ChromaDB vector store
│   ├── retrieval/              # hybrid retriever, reranker
│   ├── analysis/               # onboarding guide
│   └── llm/                    # Groq client and prompt
└── requirements.txt
```

## Limitations

- Only Python files get function-level chunking. Other languages and notebooks use line-based chunks.
- Public repositories only.
- Onboarding guides and answers come from an LLM and can contain mistakes, so verify important details in the code.
- The reranker is a general-purpose model, not trained on code.

## Roadmap

- Function-level chunking for JavaScript, TypeScript and other languages
- Larger benchmark with several repositories
- Agent mode that opens and searches files on its own
- Docker image and hosted demo