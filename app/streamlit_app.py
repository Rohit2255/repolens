import os
import sys

# Let Streamlit find the "src" package (it only adds the app/ folder by default)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from src.ingestion.repo_loader import clone_repo
from src.ingestion.file_filter import get_code_files
from src.ingestion.ast_chunker import chunk_any_file
from src.indexing.vector_store import index_chunks
from src.retrieval.hybrid_retriever import HybridRetriever
from src.retrieval.reranker import rerank
from src.analysis.onboarding import generate_onboarding
from src.llm.client import answer_question

st.set_page_config(page_title="RepoLens", page_icon="🧭", layout="wide")

if "messages" not in st.session_state:
    st.session_state.messages = []


def show_sources(chunks):
    with st.expander(f"Sources ({len(chunks)} chunks)"):
        for c in chunks:
            label = f"{c['file_path']}:{c['start_line']}-{c['end_line']}"
            if c.get("symbol"):
                label += f"  -  {c['symbol']}"
            st.markdown(f"**{label}**")
            st.code(c["text"][:1200])


# ---------- Sidebar ----------
with st.sidebar:
    st.title("🧭 RepoLens")
    st.caption("Chat with any public GitHub repository")
    url = st.text_input("GitHub URL", placeholder="https://github.com/psf/requests")
    index_clicked = st.button("Index repo", type="primary", use_container_width=True)

# ---------- Indexing ----------
if index_clicked:
    if not url.strip():
        st.sidebar.warning("Please paste a GitHub URL first.")
    else:
        try:
            with st.status("Indexing repository...", expanded=True) as status:
                st.write("Cloning repository...")
                repo_path = clone_repo(url.strip())
                repo_name = repo_path.replace("\\", "/").split("/")[-1]

                st.write("Reading and chunking files...")
                files = get_code_files(repo_path)
                chunks = [c for f in files for c in chunk_any_file(f, repo_path)]
                st.write(f"{len(files)} files, {len(chunks)} chunks. Building search indexes...")
                index_chunks(repo_name, chunks)
                retriever = HybridRetriever(repo_name, chunks)

                st.write("Writing repo overview...")
                overview = generate_onboarding(repo_path)
                status.update(label="Repository ready", state="complete", expanded=False)

            st.session_state.retriever = retriever
            st.session_state.repo_name = repo_name
            st.session_state.overview = overview
            st.session_state.messages = []
        except Exception as e:
            st.error(f"Something went wrong: {e}")

# ---------- Main area ----------
if "retriever" not in st.session_state:
    st.title("🧭 RepoLens")
    st.info("Paste a GitHub URL in the sidebar and click **Index repo** to start.")
    st.stop()

st.subheader(f"Repository: {st.session_state.repo_name}")

with st.expander("Repo overview", expanded=(len(st.session_state.messages) == 0)):
    st.markdown(st.session_state.overview)

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("sources"):
            show_sources(m["sources"])

question = st.chat_input("Ask something about this repo...")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Searching the code and thinking..."):
            candidates = st.session_state.retriever.search(question, k=20)
            top_chunks = rerank(question, candidates, top_k=8)
            answer = answer_question(question, top_chunks)
        st.markdown(answer)
        show_sources(top_chunks)

    st.session_state.messages.append(
        {"role": "assistant", "content": answer, "sources": top_chunks}
    )