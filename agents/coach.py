"""
Coach agent ("ведущий") — drives a lesson step by step.

Given a lesson (title + grammar) and its real pages/audio cues from the manifest,
it produces a short guided plan in the learner's language. Page/audio actions are
filled from real manifest data (not hallucinated); only the narration is generated.

plan(lesson_meta) -> {greeting, goal, steps:[{icon,title,say,action}]}
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
from vectorstore import Store
import profile
import llm

MODEL = os.environ.get("TUTOR_MODEL", "qwen2.5:7b")

SYSTEM = """You are an encouraging English-lesson coach for English File
Upper-Intermediate (B2). The learner speaks Russian, so write your narration in
Russian, but keep all English words/examples in English. Be warm, concise, concrete.
Return STRICT JSON only:
{"greeting":"1 short welcoming line",
 "goal":"1 line: what the learner will be able to do after this lesson",
 "look":"1-2 lines telling them to look at the book page and what to notice",
 "listen":"1-2 lines about the audio they will hear",
 "rule":"2-3 lines explaining the key grammar point simply, with ONE English example",
 "practice":"1 short line encouraging them to do the exercises"}"""

_STORE = None


def _ctx(lesson):
    global _STORE
    if _STORE is None:
        _STORE = Store()
    hits = _STORE.query(lesson, 4, where={"source": "Student's Book"})
    return "\n\n".join(d for d, _, _ in hits)


def _ollama(system, user):
    return llm.chat(system, user, fmt="json", timeout=300)


def plan(lesson_meta):
    title = lesson_meta.get("title", "")
    grammar = lesson_meta.get("grammar", "")
    pages = lesson_meta.get("book_pages", [])
    audio = lesson_meta.get("audio", [])
    cue = audio[0]["cue"] if audio else None

    # cache the slow LLM narration per lesson (steps/adaptation are rebuilt each call)
    cache_path = os.path.join(ROOT, "pipeline", "output", "coach_cache.json")
    cache = json.load(open(cache_path, encoding="utf-8")) if os.path.exists(cache_path) else {}
    lid = lesson_meta.get("id", title)
    n = cache.get(lid)
    if not n:
        facts = (f"Lesson: {title}\nGrammar focus: {grammar}\n"
                 f"Book pages: {pages}\nFirst audio cue: {cue}\n\n"
                 f"Course excerpts:\n{_ctx(title + ' ' + grammar)}")
        try:
            n = json.loads(_ollama(SYSTEM, facts))
            cache[lid] = n
            json.dump(cache, open(cache_path, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception:
            n = None
    if not n:
        n = {"greeting": f"Поехали — урок «{title}».", "goal": grammar,
             "look": "Посмотри на страницу учебника.", "listen": "Послушай аудио урока.",
             "rule": grammar, "practice": "Перейди к упражнениям."}

    steps = [
        {"icon": "👀", "title": "Посмотри", "say": n.get("look", ""),
         "action": {"type": "page", "page": pages[0] if pages else None}},
    ]
    if cue:
        steps.append({"icon": "🎧", "title": "Послушай", "say": n.get("listen", ""),
                      "action": {"type": "audio", "cue": cue,
                                 "mp3": audio[0]["mp3"]}})
    video = lesson_meta.get("video", [])
    if video:
        steps.append({"icon": "🎬", "title": "Видео", "say": n.get("listen", "")
                      and "Посмотри короткое видео с живой английской речью по теме урока.",
                      "action": {"type": "video", "id": video[0]["id"]}})
    steps.append({"icon": "📖", "title": "Правило", "say": n.get("rule", ""),
                  "action": {"type": "tutor"}})
    steps.append({"icon": "✏️", "title": "Практика", "say": n.get("practice", ""),
                  "action": {"type": "exercise"}})
    steps.append({"icon": "🎤", "title": "Произношение",
                  "say": "Проговори несколько фраз вслух — проверим произношение по словам.",
                  "action": {"type": "speak"}})
    steps.append({"icon": "🎯", "title": "Тест урока",
                  "say": "Финальный тест: набери 70% и больше, чтобы открыть следующий урок.",
                  "action": {"type": "test"}})
    wb = lesson_meta.get("workbook", [])
    if wb:
        steps.append({"icon": "📓", "title": "Workbook",
                      "say": f"Закрепи в рабочей тетради: открой Workbook стр. {wb[0]['wb_page']} "
                             f"и сделай упражнения. Ответы — по кнопке «Показать ключ».",
                      "action": {"type": "workbook", "wb_page": wb[0]["wb_page"]}})

    # Adaptive: if the learner has weak topics, open with a review step.
    try:
        prog = profile.summary()
    except Exception:
        prog = {"weak": [], "total_attempts": 0}
    weak = [w for w in prog.get("weak", []) if w["mastery"] < 70]
    if weak:
        topics = ", ".join(w["topic"] for w in weak[:2])
        steps.insert(0, {
            "icon": "🔁", "title": "Повторение",
            "say": f"В прошлый раз сложно далось: {topics} ({weak[0]['mastery']}%). "
                   f"Начнём с короткого повторения — это закрепит слабые места.",
            "action": {"type": "review"}})
        greeting = n.get("greeting", "")
        n["greeting"] = greeting + f" Сегодня подтянем твои слабые темы."

    return {"greeting": n.get("greeting", ""), "goal": n.get("goal", grammar),
            "steps": steps, "weak": weak[:3]}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest-index", type=int, default=2)
    args = ap.parse_args()
    man = json.load(open(os.path.join(ROOT, "pipeline", "output", "lesson_manifest.json"),
                         encoding="utf-8"))
    print(json.dumps(plan(man[args.manifest_index]), ensure_ascii=False, indent=2))
