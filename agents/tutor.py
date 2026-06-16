"""
Tutor agent — answers a learner's question grounded in the English File course.

Backend: Ollama (local, default), Gemini, or Anthropic (if ANTHROPIC_API_KEY set
and TUTOR_BACKEND=anthropic). Retrieval from ChromaDB; answer cites lesson + page.

Run:  python agents/tutor.py "How do I use the present perfect continuous?"
Env:  TUTOR_BACKEND=ollama|gemini|anthropic   TUTOR_MODEL=qwen2.5:7b
"""
import argparse, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
from vectorstore import Store
import llm

BACKEND = os.environ.get("TUTOR_BACKEND", "ollama")
MODEL = os.environ.get("TUTOR_MODEL", "qwen2.5:7b")

SYSTEM = """You are a friendly, precise English tutor for English File
Upper-Intermediate (B2). Rules:
- Explain using ONLY the provided course excerpts; don't invent contradicting rules.
- Always cite the source, e.g. "(File 2A 'Doctor, doctor!', p.18)".
- Be concise, Upper-Intermediate level, with 1-2 clear examples.
- If the excerpts don't cover it, say so and point to the closest lesson.
- You may explain in the learner's language; keep English examples in English."""


_STORE = None


def retrieve(question, k=5):
    global _STORE
    if _STORE is None:
        _STORE = Store()
    out = []
    for doc, meta, _ in _STORE.query(question, k):
        cite = (f"{meta['source']} — {meta['title']} "
                f"(File {meta['file']}{meta['section']}), p.{meta['book_page']}")
        out.append((cite, doc))
    return out


def ask_ollama(system, user):
    return llm.chat(system, user, timeout=180)


def ask_anthropic(system, user):
    import anthropic
    c = anthropic.Anthropic()
    m = c.messages.create(model=os.environ.get("TUTOR_MODEL", "claude-sonnet-4-6"),
                          max_tokens=1024, system=system,
                          messages=[{"role": "user", "content": user}])
    return m.content[0].text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("-k", type=int, default=5)
    args = ap.parse_args()

    chunks = retrieve(args.question, args.k)
    context = "\n\n".join(f"[{i+1}] SOURCE: {c}\n{d}" for i, (c, d) in enumerate(chunks))
    user = f"Course excerpts:\n{context}\n\nLearner's question: {args.question}"

    if BACKEND == "anthropic" and os.environ.get("ANTHROPIC_API_KEY"):
        answer = ask_anthropic(SYSTEM, user)
    else:
        answer = ask_ollama(SYSTEM, user)

    print(answer)
    print("\n--- sources ---")
    for cite, _ in chunks:
        print(" -", cite)


if __name__ == "__main__":
    main()
