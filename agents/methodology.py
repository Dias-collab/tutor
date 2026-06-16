"""
Methodology engine: placement test -> skill profile -> roadmap -> gap analysis.

- generate_placement(): diagnostic MC questions across all B2 topics (tagged by topic).
- build_roadmap(skill_profile): personalized ordered plan (weak topics first).
- gap_analysis(skill_profile, recent_errors): under-learned topics + recommendations.
- level_from(skill_profile): overall level estimate.

Pure-logic parts (roadmap, gaps, level) are deterministic; only placement uses the LLM.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "pipeline", "output")
sys.path.insert(0, os.path.join(ROOT, "agents"))
import llm
MODEL = os.environ.get("TUTOR_MODEL", "qwen2.5:7b")

WEAK, OK = 60, 80  # mastery thresholds


def topics():
    return json.load(open(os.path.join(OUT, "topics.json"), encoding="utf-8"))


def _ollama(system, user):
    return llm.chat(system, user, fmt="json", timeout=300)


PLACE_SYS = """You write diagnostic multiple-choice questions for an English B2 placement test.
One question per given topic, testing whether the learner controls that grammar point.
Return STRICT JSON: {"questions":[{"topic_id":"T-..","prompt":"sentence with ___",
"options":["a","b","c"],"answer":"the correct option verbatim"}]}.
Keep each question short and unambiguous; exactly one correct option."""


def generate_placement(chunk=7):
    """One question per topic, cached to disk so it loads instantly after first build."""
    cache_path = os.path.join(OUT, "placement_cache.json")
    if os.path.exists(cache_path):
        cached = json.load(open(cache_path, encoding="utf-8"))
        if cached:
            return cached
    ts = topics()
    out = []
    for i in range(0, len(ts), chunk):
        batch = ts[i:i + chunk]
        spec = "\n".join(f'{t["id"]}: {t["title"]} ({t["grammar"]})' for t in batch)
        try:
            data = json.loads(_ollama(PLACE_SYS, f"Topics:\n{spec}\n\nOne question per topic."))
            for q in data.get("questions", []):
                if q.get("topic_id") and q.get("answer"):
                    out.append(q)
        except Exception:
            continue
    # attach topic titles
    by_id = {t["id"]: t for t in ts}
    for q in out:
        t = by_id.get(q["topic_id"], {})
        q["topic_title"] = t.get("title", q["topic_id"])
    if out:
        json.dump(out, open(cache_path, "w", encoding="utf-8"), ensure_ascii=False)
    return out


def level_from(skill_profile):
    seen = [v["mastery"] for v in skill_profile.values() if v.get("attempts", 0) > 0]
    if not seen:
        return "не определён"
    avg = sum(seen) / len(seen)
    return "ниже B2" if avg < 55 else ("B2" if avg < 80 else "выше B2 (C1)")


def build_roadmap(skill_profile):
    """Weak topics first; strong ones marked done/light. Order follows priority then course order."""
    ts = topics()
    rows = []
    for t in ts:
        s = skill_profile.get(t["id"], {"mastery": 0, "attempts": 0})
        m, att = s["mastery"], s.get("attempts", 0)
        if att == 0:
            status, why = "active", "не проверено — пройти"
        elif m < WEAK:
            status, why = "active", f"слабая тема ({m}%) — приоритет"
        elif m < OK:
            status, why = "active", f"в развитии ({m}%) — закрепить"
        else:
            status, why = "done", f"освоено ({m}%)"
        rows.append({"topic_id": t["id"], "title": t["title"], "lesson": t["lesson"],
                     "file": t["file"], "section": t["section"],
                     "destination_b2": t["destination_b2"],
                     "dest_unit": t.get("dest_unit"), "dest_page": t.get("dest_page"),
                     "mastery": m, "status": status, "target": OK, "why": why,
                     "priority": (0 if att and m < WEAK else 1 if att == 0 else
                                  2 if m < OK else 3)})
    rows.sort(key=lambda r: (r["priority"], r["file"], r["section"]))
    return rows


def gap_analysis(skill_profile, recent_errors=None):
    recent_errors = recent_errors or []
    gaps = []
    for t in topics():
        s = skill_profile.get(t["id"])
        if not s or s.get("attempts", 0) < 1:
            continue
        m, att = s["mastery"], s["attempts"]
        if m < WEAK:
            reason = f"низкая освоенность {m}% за {att} попыт."
            action = f"добивка + повторение; Destination B2: {t['destination_b2']}"
            gaps.append({"topic_id": t["id"], "title": t["title"], "mastery": m,
                         "reason": reason, "action": action, "lesson": t["lesson"],
                         "dest_unit": t.get("dest_unit"), "dest_page": t.get("dest_page")})
    # error-pattern hint from recent mistakes
    by_grammar = {}
    for e in recent_errors:
        by_grammar[e.get("grammar", "")] = by_grammar.get(e.get("grammar", ""), 0) + 1
    repeated = [g for g, c in by_grammar.items() if c >= 2 and g]
    gaps.sort(key=lambda g: g["mastery"])
    return {"gaps": gaps[:6], "repeated_error_topics": repeated}


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "place":
        print(json.dumps(generate_placement(), ensure_ascii=False, indent=2))
    else:
        demo = {"T-2A": {"mastery": 40, "attempts": 3}, "T-8A": {"mastery": 90, "attempts": 2}}
        print("level:", level_from(demo))
        print(json.dumps(build_roadmap(demo)[:4], ensure_ascii=False, indent=2))
        print(json.dumps(gap_analysis(demo), ensure_ascii=False, indent=2))
