import os

SKIP_DIRS = {
    ".git", "node_modules", "venv", ".venv", "__pycache__",
    "dist", "build", ".idea", ".vscode", ".ipynb_checkpoints",
}

ALLOWED_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go", ".rs",
    ".cpp", ".c", ".h", ".cs", ".rb", ".php", ".sql",
    ".md", ".txt", ".yml", ".yaml", ".json", ".toml", ".ipynb",
}

MAX_FILE_SIZE = 200_000  # bytes (~200 KB)


def get_code_files(repo_path: str) -> list[str]:
    """Walk a repo and return paths of useful text/code files."""
    files = []
    for root, dirs, filenames in os.walk(repo_path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in filenames:
            ext = os.path.splitext(name)[1].lower()
            if ext not in ALLOWED_EXTENSIONS:
                continue
            path = os.path.join(root, name)
            if os.path.getsize(path) > MAX_FILE_SIZE:
                continue
            files.append(path)
    return files