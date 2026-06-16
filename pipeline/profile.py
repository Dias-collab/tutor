"""
Learner profile / progress store (local JSON).

Records every graded attempt and aggregates mastery per lesson and per grammar topic,
plus a list of recent mistakes. Feeds the Progress view and lets the Coach adapt.

File: pipeline/output/profile.json
"""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "pipeline", "output", "profile.json")


def topic_of(lesson_id):
    """EF4e-UpperInt-2A -> T-2A"""
    m = re.search(r"-(\d+[AB])$", lesson_id or "")
    return f"T-{m.group(1)}" if m else None


PASS_THRESHOLD = 0.7  # доля верных в тесте урока, чтобы открыть следующий


def _load():
    if os.path.exists(PATH):
        p = json.load(open(PATH, encoding="utf-8"))
        p.setdefault("vocab", {"known": [], "learning": []})
        p.setdefault("completed", [])
        p.setdefault("skill_profile", {})
        p.setdefault("level", "не определён")
        return p
    return {"by_lesson": {}, "by_grammar": {}, "recent_errors": [], "total_attempts": 0,
            "vocab": {"known": [], "learning": []}, "completed": [],
            "skill_profile": {}, "level": "не определён"}


def apply_placement(per_topic):
    """per_topic = {topic_id: {correct, total}} from the placement test."""
    p = _load()
    sp = p.setdefault("skill_profile", {})
    for tid, d in per_topic.items():
        total = d.get("total", 0)
        sp[tid] = {"mastery": round(100 * d.get("correct", 0) / total) if total else 0,
                   "attempts": total}
    _save(p)
    return sp


def update_topic_score(topic_id, correct, total):
    """EWMA update of a topic's mastery after a lesson test."""
    if not topic_id or not total:
        return
    p = _load()
    sp = p.setdefault("skill_profile", {})
    target = 100 * correct / total
    cur = sp.get(topic_id)
    if cur and cur.get("attempts"):
        sp[topic_id] = {"mastery": round(0.5 * cur["mastery"] + 0.5 * target),
                        "attempts": cur["attempts"] + 1}
    else:
        sp[topic_id] = {"mastery": round(target), "attempts": 1}
    _save(p)


def skill_profile():
    return _load().get("skill_profile", {})


def set_level(level):
    p = _load(); p["level"] = level; _save(p)


def complete_lesson(lesson_id, correct, total):
    """Mark a lesson passed if the test score reaches the threshold."""
    p = _load()
    score = round(100 * correct / total) if total else 0
    passed = total > 0 and correct / total >= PASS_THRESHOLD
    if passed and lesson_id and lesson_id not in p["completed"]:
        p["completed"].append(lesson_id)
    _save(p)
    update_topic_score(topic_of(lesson_id), correct, total)
    return {"passed": passed, "score": score,
            "threshold": round(PASS_THRESHOLD * 100), "completed": p["completed"]}


def mark_vocab(word, status):
    p = _load()
    for k in ("known", "learning"):
        if word in p["vocab"][k]:
            p["vocab"][k].remove(word)
    if status in ("known", "learning"):
        p["vocab"][status].append(word)
    _save(p)
    return {"known": len(p["vocab"]["known"]), "learning": len(p["vocab"]["learning"])}


def vocab_status():
    v = _load()["vocab"]
    return {"known": v["known"], "learning": v["learning"],
            "known_count": len(v["known"]), "learning_count": len(v["learning"])}


def _save(p):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    json.dump(p, open(PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def record(lesson_id, lesson_title, grammar, correct, prompt="", given="", expected="", seq=0):
    p = _load()
    p["total_attempts"] += 1
    for bucket, key, label in [("by_lesson", lesson_id or "?", lesson_title),
                               ("by_grammar", grammar or "?", grammar)]:
        d = p[bucket].setdefault(key, {"label": label, "correct": 0, "total": 0})
        d["total"] += 1
        d["correct"] += 1 if correct else 0
    if not correct:
        p["recent_errors"].insert(0, {"lesson": lesson_title, "grammar": grammar,
                                      "prompt": prompt, "given": given, "expected": expected})
        p["recent_errors"] = p["recent_errors"][:20]
    _save(p)
    return summary()


def summary():
    p = _load()

    def pct(d):
        return round(100 * d["correct"] / d["total"]) if d["total"] else 0

    lessons = [{"id": k, "label": v["label"], "correct": v["correct"],
                "total": v["total"], "mastery": pct(v)} for k, v in p["by_lesson"].items()]
    grammar = [{"topic": v["label"], "correct": v["correct"], "total": v["total"],
                "mastery": pct(v)} for v in p["by_grammar"].values()]
    weak = sorted([g for g in grammar if g["total"] >= 1], key=lambda g: g["mastery"])[:5]
    v = p.get("vocab", {"known": [], "learning": []})
    return {"total_attempts": p["total_attempts"],
            "lessons": sorted(lessons, key=lambda x: x["id"]),
            "grammar": grammar, "weak": weak,
            "recent_errors": p["recent_errors"][:8],
            "vocab": {"known_count": len(v["known"]), "learning_count": len(v["learning"])},
            "completed": p.get("completed", []),
            "level": p.get("level", "не определён"),
            "skill_profile": p.get("skill_profile", {})}


if __name__ == "__main__":
    print(json.dumps(summary(), ensure_ascii=False, indent=2))
