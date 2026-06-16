"""
Build INTERACTIVE exercises from the REAL Workbook — actual book tasks + real answer key,
not AI-invented. The model only *structures* the OCR text into fillable items; it is told
to use ONLY the provided book text and to skip anything it cannot ground.

build(lesson_meta) -> list of {task, prompt, answer, source}
"""
import glob, json, os, re, sys
import llm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "pipeline", "output")
MODEL = os.environ.get("TUTOR_MODEL", "qwen2.5:7b")

SYSTEM = """You turn REAL English File Workbook exercises into interactive fill-in items.
Input: (1) actual exercise text from the Workbook, (2) the real answer key.

Do this for each gap-fill / sentence item you can match to an answer:
- Take the real sentence, replace the word(s) the learner must produce with one blank "(...)".
- Put the removed word(s) into "answer" (exactly as in the key/sentence, non-empty).
- Write a short Russian instruction in "task".
Use ONLY the given text. Invent nothing. Skip any item you cannot answer from the key.

WORKED EXAMPLE
Exercise line: "I loved that book, but my wife didn't love that book."
Correct JSON item:
{"task":"Уберите повтор — впишите вспомогательный глагол","prompt":"I loved that book, but my wife (...).","answer":"didn't"}

Now return STRICT JSON of the same shape:
{"exercises":[{"task":"...","prompt":"... (...) ...","answer":"..."}]}"""


def _ans_blocks():
    """Parse the answer key OCR into {printed_page: combined_text}."""
    blocks = {}
    for path in sorted(glob.glob(os.path.join(OUT, "WBANS", "page_*.txt"))):
        txt = open(path, encoding="utf-8").read()
        for m in re.finditer(r"P(\d{2,3})", txt):
            page = int(m.group(1))
            blocks.setdefault(page, "")
            blocks[page] += "\n" + txt
    return blocks


def _is_answer_line(s):
    """Keep real answer phrases; drop OCR noise from the (mangled) number column."""
    s = s.strip()
    if len(s) < 3:
        return False
    toks = s.split()
    if not toks:
        return False
    short = sum(1 for t in toks if len(t) <= 2)
    if short / len(toks) > 0.6:           # "Oo O ON OO KF W", "NO"
        return False
    letters = sum(c.isalpha() for c in s)
    return letters >= len(s) * 0.5


def wb_answers(wb_page):
    """Real answer key for a Workbook page, grouped by exercise and numbered 1..N.
    wb_page = печатный номер (ключ помечен P{printed})."""
    blocks = _ans_blocks()
    raw = ""
    for pg in range(wb_page - 1, wb_page + 2):
        if pg in blocks:
            raw += blocks[pg]
    # split into groups by "P.., exercise X answers" headers
    parts = re.split(r"(P\d{2,3},\s*exercise[^\n]*answers)", raw)
    groups = []
    i = 1
    while i < len(parts):
        header = re.sub(r"^P\d+,\s*", "", parts[i]).strip().rstrip("answers").strip()
        body = parts[i + 1] if i + 1 < len(parts) else ""
        answers = [ln.strip() for ln in body.splitlines() if _is_answer_line(ln)]
        if answers:
            groups.append({"exercise": header, "answers": answers[:15]})
        i += 2
    # which answer-key SCAN page to open (so the learner can read all answers as printed)
    key_scan = 1
    mp = os.path.join(OUT, "wbans_map.json")
    if os.path.exists(mp):
        m = json.load(open(mp, encoding="utf-8"))
        for p in (wb_page, wb_page - 1, wb_page + 1):
            if str(p) in m:
                key_scan = m[str(p)]; break
    return {"groups": groups, "raw": raw.strip(), "key_scan_page": key_scan, "key_total": 26}


def _ollama(system, user):
    return llm.chat(system, user, fmt="json", timeout=300)


def build(lesson_meta, max_items=6):
    wb_pages = [w["wb_page"] for w in lesson_meta.get("workbook", [])]
    if not wb_pages:
        return []
    # real exercise text from the lesson's Workbook pages
    ex_text = ""
    for p in wb_pages:
        f = os.path.join(OUT, "WB", f"page_{p:03}.txt")
        if os.path.exists(f):
            ex_text += f"\n--- Workbook page {p} ---\n" + open(f, encoding="utf-8").read()
    # answer key for nearby printed pages (OCR offset varies 0..2)
    ans = _ans_blocks()
    lo, hi = min(wb_pages) - 1, max(wb_pages) + 1
    ans_text = "".join(t for pg, t in sorted(ans.items()) if lo <= pg <= hi)

    user = (f"WORKBOOK EXERCISES (real):\n{ex_text[:4000]}\n\n"
            f"ANSWER KEY (real):\n{ans_text[:2500]}\n\n"
            f"Make up to {max_items} interactive items from the gap-fill / sentence-writing "
            f"exercises above. Use real wording and real answers only.")
    try:
        data = json.loads(_ollama(SYSTEM, user))
        items = data.get("exercises", [])
    except Exception:
        items = []
    # keep only well-formed items: non-empty answer and a visible blank
    good = [it for it in items
            if str(it.get("answer", "")).strip() and "(" in str(it.get("prompt", ""))]
    for i, it in enumerate(good[:max_items]):
        it["id"] = i + 1
        it["type"] = "book"
        it["source"] = f"Workbook p.{min(wb_pages)}"
    return good[:max_items]


if __name__ == "__main__":
    man = json.load(open(os.path.join(OUT, "lesson_manifest.json"), encoding="utf-8"))
    idx = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    for e in build(man[idx]):
        print(f"\n[{e['id']}] {e.get('task','')}\n  {e['prompt']}\n  => {e['answer']}  ({e['source']})")
