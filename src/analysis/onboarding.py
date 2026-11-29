import os

from dotenv import load_dotenv
from groq import Groq

from src.ingestion.file_filter import SKIP_DIRS
from src.llm.client import MODEL

load_dotenv()

KEY_FILES = [
    "README.md", "README.rst", "README.txt", "README",
    "requirements.txt", "pyproject.toml", "setup.py", "setup.cfg",
    "package.json", "Dockerfile", "docker-compose.yml", "Makefile",
    "main.py", "app.py", "manage.py", "__main__.py", "index.js", "server.js",
]

MAX_TREE_LINES = 250
MAX_FILE_CHARS = 4000

ONBOARDING_PROMPT = """You are RepoLens. A developer is opening an unfamiliar GitHub repository for the first time.
Using ONLY the folder structure and key files provided, write a short onboarding guide with these sections:

1. What this project does (2-3 sentences, plain language)
2. Tech stack (languages, main libraries, tools)
3. Folder map (what each important folder or file is for, one line each)
4. Entry points (where execution or usage starts)
5. How to set up and run it (step by step, only if the files make it clear)
6. Where to start reading the code (3-5 files, in a sensible order)

If something is not clear from the provided files, write "not clear from the provided files" instead of guessing.
Be concise."""


def build_tree(repo_path: str, max_depth: int = 3) -> str:
    """Return a compact folder tree of the repo."""
    lines = []
    for root, dirs, files in os.walk(repo_path):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        rel = os.path.relpath(root, repo_path)
        depth = 0 if rel == "." else rel.count(os.sep) + 1
        if depth >= max_depth:
            dirs[:] = []
        indent = "  " * depth
        lines.append(f"{indent}{os.path.basename(os.path.abspath(root))}/")
        for name in sorted(files)[:40]:
            lines.append(f"{indent}  {name}")
        if len(lines) >= MAX_TREE_LINES:
            break
    return "\n".join(lines[:MAX_TREE_LINES])


def read_key_files(repo_path: str) -> list[str]:
    """Read README and config files that exist in the repo root."""
    found = []
    for name in KEY_FILES:
        path = os.path.join(repo_path, name)
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read(MAX_FILE_CHARS)
            found.append(f"### {name}\n{content}")
    return found


def generate_onboarding(repo_path: str) -> str:
    tree = build_tree(repo_path)
    key_files = "\n\n".join(read_key_files(repo_path))
    context = f"FOLDER STRUCTURE:\n{tree}\n\nKEY FILES:\n{key_files}"

    client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    response = client.chat.completions.create(
        model=MODEL,
        temperature=0.1,
        messages=[
            {"role": "system", "content": ONBOARDING_PROMPT},
            {"role": "user", "content": context},
        ],
    )
    return response.choices[0].message.content
