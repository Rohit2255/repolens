import json
import os

CHUNK_LINES = 40
OVERLAP = 5


def read_file_text(path: str) -> str:
    """Read a file as text. For notebooks, convert cells into plain text."""
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        raw = f.read()

    if path.lower().endswith(".ipynb"):
        try:
            nb = json.loads(raw)
        except json.JSONDecodeError:
            return raw
        parts = []
        for i, cell in enumerate(nb.get("cells", []), start=1):
            source = "".join(cell.get("source", []))
            if source.strip():
                parts.append(f"# --- {cell.get('cell_type', 'cell')} {i} ---\n{source}")
        return "\n\n".join(parts)

    return raw


def chunk_file(path: str, repo_path: str) -> list[dict]:
    """Split one file into overlapping chunks with file path and line numbers."""
    text = read_file_text(path)
    lines = text.splitlines()
    rel_path = os.path.relpath(path, repo_path)

    chunks = []
    step = CHUNK_LINES - OVERLAP
    for start in range(0, len(lines), step):
        end = min(start + CHUNK_LINES, len(lines))
        chunk_text = "\n".join(lines[start:end]).strip()
        if chunk_text:
            chunks.append({
                "text": chunk_text,
                "file_path": rel_path,
                "start_line": start + 1,
                "end_line": end,
            })
        if end == len(lines):
            break
    return chunks