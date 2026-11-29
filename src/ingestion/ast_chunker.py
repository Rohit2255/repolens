import os

import tree_sitter_python as tsp
from tree_sitter import Language, Parser

from src.ingestion.chunker import chunk_file, read_file_text

PY_PARSER = Parser(Language(tsp.language()))

MAX_CHUNK_LINES = 120   # bigger than this gets split into parts
SMALL_CLASS_LINES = 80  # classes up to this size stay as one chunk


def _name(node) -> str:
    n = node.child_by_field_name("name")
    return n.text.decode("utf-8") if n else "unknown"


def _unwrap(node):
    """For decorated functions/classes, return the actual definition node."""
    if node.type == "decorated_definition":
        inner = node.child_by_field_name("definition")
        return inner if inner is not None else node
    return node


def _make_chunks(lines, start, end, rel_path, symbol) -> list[dict]:
    """Build chunks for lines[start..end] (1-based, inclusive)."""
    out = []
    total = end - start + 1
    part = 0
    for s in range(start, end + 1, MAX_CHUNK_LINES):
        e = min(s + MAX_CHUNK_LINES - 1, end)
        part += 1
        label = symbol if total <= MAX_CHUNK_LINES else f"{symbol} (part {part})"
        body = "\n".join(lines[s - 1:e]).strip()
        if body:
            out.append({
                "text": f"# File: {rel_path}\n# Symbol: {label}\n{body}",
                "file_path": rel_path,
                "start_line": s,
                "end_line": e,
                "symbol": label,
            })
    return out


def chunk_python_file(path: str, repo_path: str) -> list[dict]:
    text = read_file_text(path)
    lines = text.split("\n")
    rel_path = os.path.relpath(path, repo_path)
    tree = PY_PARSER.parse(text.encode("utf-8"))

    chunks = []
    first_def_line = None

    for node in tree.root_node.children:
        inner = _unwrap(node)
        if inner.type not in ("function_definition", "class_definition"):
            continue

        start = node.start_point[0] + 1
        end = node.end_point[0] + 1
        if first_def_line is None:
            first_def_line = start
        name = _name(inner)

        if inner.type == "function_definition":
            chunks += _make_chunks(lines, start, end, rel_path, name)
            continue

        # class
        if end - start + 1 <= SMALL_CLASS_LINES:
            chunks += _make_chunks(lines, start, end, rel_path, name)
            continue

        body = inner.child_by_field_name("body")
        methods = []
        if body is not None:
            for child in body.children:
                if _unwrap(child).type == "function_definition":
                    methods.append(child)

        if not methods:
            chunks += _make_chunks(lines, start, end, rel_path, name)
            continue

        first_method_line = methods[0].start_point[0] + 1
        if first_method_line > start:
            chunks += _make_chunks(lines, start, first_method_line - 1, rel_path, name)
        for m in methods:
            m_name = _name(_unwrap(m))
            chunks += _make_chunks(
                lines,
                m.start_point[0] + 1,
                m.end_point[0] + 1,
                rel_path,
                f"{name}.{m_name}",
            )

    # imports / module docstring before the first function or class
    if first_def_line and first_def_line > 1:
        chunks = _make_chunks(lines, 1, first_def_line - 1, rel_path, "module header") + chunks

    return chunks


def chunk_any_file(path: str, repo_path: str) -> list[dict]:
    """Python files -> function/class chunks. Everything else -> line chunks."""
    if path.lower().endswith(".py"):
        try:
            chunks = chunk_python_file(path, repo_path)
            if chunks:
                return chunks
        except Exception as e:
            print(f"AST chunking failed for {path}: {e}")

    chunks = chunk_file(path, repo_path)
    for c in chunks:
        c.setdefault("symbol", "")
    return chunks