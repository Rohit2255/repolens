import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

MODEL = "openai/gpt-oss-120b"

SYSTEM_PROMPT = """You are RepoLens, an assistant that helps developers understand a GitHub repository.
Answer the question using ONLY the code/context chunks provided.
Cite sources as [file_path:start_line-end_line] after the claims they support.
If the chunks do not contain the answer, say you could not find it in the retrieved code.
Be concise and clear."""


def build_context(chunks: list[dict]) -> str:
    parts = []
    for c in chunks:
        header = f"[{c['file_path']}:{c['start_line']}-{c['end_line']}]"
        parts.append(f"{header}\n{c['text']}")
    return "\n\n---\n\n".join(parts)


def answer_question(question: str, chunks: list[dict]) -> str:
    client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    context = build_context(chunks)

    response = client.chat.completions.create(
        model=MODEL,
        temperature=0.1,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Context chunks:\n\n{context}\n\nQuestion: {question}",
            },
        ],
    )
    return response.choices[0].message.content
