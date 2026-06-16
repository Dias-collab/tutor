"""Vocabulary helper: return a short Russian translation + English example.

Results are cached to pipeline/output/vocab_cache.json so each word is
generated once. The LLM backend is selected in agents/llm.py.
"""

import json
import os
import sys

import llm


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "pipeline", "output", "vocab_cache.json")

SYSTEM = """You explain one English word for a Russian B2 learner. Return STRICT JSON:
{"translation":"short Russian translation","example":"one short natural English sentence using the word"}."""


def _load():
    return json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}


def define(word):
    cache = _load()
    if word in cache:
        return cache[word]
    try:
        data = json.loads(llm.chat(SYSTEM, f'Word: "{word}"', fmt="json", timeout=120))
    except Exception:
        data = {"translation": "-", "example": ""}
    cache[word] = data
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return data


if __name__ == "__main__":
    print(define(sys.argv[1] if len(sys.argv) > 1 else "scruffy"))
