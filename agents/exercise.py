"""
Exercise + Grader agents (local, Ollama).

generate(lesson)      -> list of exercises grounded in the lesson's grammar/vocab,
                         each with its own answer + hint (structured JSON).
grade(exercise, ans)  -> verdict: correct/incorrect + short feedback.
                         Exact-match first; falls back to the model for variants.

CLI:  python agents/exercise.py --lesson "Doctor, doctor!" --n 5
      python agents/exercise.py --grade '<exercise json>' --answer "has been feeling"
"""
import argparse, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
from vectorstore import Store
import llm

MODEL = os.environ.get("TUTOR_MODEL", "qwen2.5:7b")

GEN_SYSTEM = """You are an English exercise writer for English File Upper-Intermediate (B2).
Use ONLY the grammar/vocabulary in the course excerpts. Return STRICT JSON only:
{"exercises":[{"type":"gap-fill|multiple-choice|transform",
  "task":"short clear instruction in Russian of what to do",
  "prompt":"the sentence/question; mark the blank with exactly one (...)",
  "options":["a","b","c"] or null,
  "answer":"the single correct word/phrase the learner must type",
  "hint":"short tip in Russian"}]}
Rules:
- EXACTLY ONE blank "(...)" per gap-fill/transform prompt; answer is what fills it.
- The "answer" must be short (1-4 words) and unambiguous.
- For multiple-choice give 3-4 options; "answer" must equal one option verbatim.
- "task" tells the learner plainly what to write (e.g. "Впишите глагол в нужной форме").
- No commentary outside JSON."""

GRADE_SYSTEM = """You grade one short English answer for an Upper-Intermediate learner.
Given the exercise, the correct answer, and the learner's answer, decide if the learner is
right (accept valid equivalents: contractions, spacing, case, obvious synonyms).
Return STRICT JSON: {"correct":true|false,"feedback":"one short helpful sentence"}."""


def _ollama(system, user, fmt="json"):
    return llm.chat(system, user, fmt=fmt, timeout=300)


_STORE = None


def retrieve_lesson(lesson, k=6):
    global _STORE
    if _STORE is None:
        _STORE = Store()
    hits = _STORE.query(lesson, k, where={"source": "Student's Book"})
    return "\n\n".join(d for d, _, _ in hits)


CACHE = os.path.join(ROOT, "pipeline", "output", "exercise_cache.json")


def _cache_load():
    return json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}


def generate(lesson, n=15, fresh=False):
    cache = _cache_load()
    if not fresh and cache.get(lesson) and len(cache[lesson]) >= min(n, 5):
        return cache[lesson][:n]
    context = retrieve_lesson(lesson)
    user = (f"Course excerpts for the lesson '{lesson}':\n{context}\n\n"
            f"Write {n} varied exercises practising this lesson's grammar/vocabulary.")
    raw = _ollama(GEN_SYSTEM, user)
    try:
        data = json.loads(raw)
        ex = data.get("exercises", data if isinstance(data, list) else [])
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        ex = json.loads(m.group(0)).get("exercises", []) if m else []
    for i, e in enumerate(ex):
        e["id"] = i + 1
    ex = ex[:n]
    if ex:
        cache[lesson] = ex
        json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
    return ex


def _norm(s):
    return re.sub(r"\s+", " ", str(s).strip().lower()).strip(" .")


def grade(exercise, learner_answer):
    correct = exercise.get("answer", "")
    if _norm(learner_answer) == _norm(correct):
        return {"correct": True, "feedback": "Correct!"}
    user = (f"Exercise: {exercise.get('prompt')}\nCorrect answer: {correct}\n"
            f"Learner's answer: {learner_answer}")
    try:
        return json.loads(_ollama(GRADE_SYSTEM, user))
    except Exception:
        return {"correct": False, "feedback": f"Expected: {correct}"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lesson")
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--grade")
    ap.add_argument("--answer")
    args = ap.parse_args()

    if args.grade:
        print(json.dumps(grade(json.loads(args.grade), args.answer or ""), ensure_ascii=False))
        return
    ex = generate(args.lesson, args.n)
    for e in ex:
        opts = f"  options: {e['options']}" if e.get("options") else ""
        print(f"\n[{e['id']}] ({e['type']}) {e['prompt']}{opts}")
        print(f"    answer: {e['answer']}   hint: {e.get('hint','')}")


if __name__ == "__main__":
    main()
