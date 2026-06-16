"""
Pre-generate ~15 exercises per lesson in small batches (to avoid Ollama timeouts),
dedupe, and write them to exercise_cache.json so the app serves them instantly.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "agents"))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import exercise

OUT = os.path.join(ROOT, "pipeline", "output")
CACHE = os.path.join(OUT, "exercise_cache.json")
TARGET, BATCH, MAX_BATCHES = 15, 6, 4


def one_batch(lesson, n):
    import re
    context = exercise.retrieve_lesson(lesson)
    user = (f"Course excerpts for the lesson '{lesson}':\n{context}\n\n"
            f"Write {n} varied exercises practising this lesson's grammar/vocabulary.")
    raw = exercise._ollama(exercise.GEN_SYSTEM, user)
    try:
        data = json.loads(raw)
        ex = data.get("exercises", data if isinstance(data, list) else [])
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        ex = json.loads(m.group(0)).get("exercises", []) if m else []
    return ex


def main():
    man = json.load(open(os.path.join(OUT, "lesson_manifest.json"), encoding="utf-8"))
    cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    for i, l in enumerate(man):
        key = l["title"] + " " + l["grammar"]
        items, seen = [], set()
        for b in range(MAX_BATCHES):
            if len(items) >= TARGET:
                break
            try:
                for e in one_batch(key, BATCH):
                    p = (e.get("prompt") or "").strip().lower()
                    if p and p not in seen and e.get("answer"):
                        seen.add(p); items.append(e)
            except Exception as ex_err:
                print(f"  batch error: {ex_err}", flush=True)
        for j, e in enumerate(items):
            e["id"] = j + 1
        cache[key] = items[:TARGET]
        json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
        print(f"{i+1}/{len(man)} {l['id']}: {len(cache[key])} exercises", flush=True)
    print("DONE")


if __name__ == "__main__":
    main()
