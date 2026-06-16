"""
Canonical skeleton of English File 4e Upper-Intermediate Student's Book.
Parsed from the OCR'd contents pages. PDF page = book page + 1 (verified anchor:
book p.56 'Night night' -> PDF page_057).

Outputs pipeline/output/SB_structure.json — the address grid that audio/video/
mindmaps/answers attach to.
"""
import json, os

OFFSET = 1  # pdf_page = book_page + OFFSET

# (file_no, section, book_page, title, grammar)
LESSONS = [
    (1, "A", 6,  "Questions and answers", "question formation"),
    (1, "B", 10, "It's a mystery", "auxiliary verbs; the..., the..."),
    (2, "A", 16, "Doctor, doctor!", "present perfect simple and continuous"),
    (2, "B", 20, "Act your age", "using adjectives as nouns, adjective order"),
    (3, "A", 26, "Fasten your seat belts", "narrative tenses, past perfect continuous, so/such...that"),
    (3, "B", 30, "A really good ending?", "the position of adverbs and adverbial phrases"),
    (4, "A", 36, "Stormy weather", "future perfect and future continuous"),
    (4, "B", 40, "A risky business", "zero and first conditionals, future time clauses"),
    (5, "A", 46, "I'm a survivor", "unreal conditionals"),
    (5, "B", 50, "Wish you were here", "wish for present/future, wish for past"),
    (6, "A", 56, "Night night", "used to, be used to, get used to"),
    (6, "B", 60, "Music to my ears", "gerunds and infinitives"),
    (7, "A", 66, "Let's not argue", "past modals: must have, etc., would rather"),
    (7, "B", 70, "It's all an act", "verbs of the senses"),
    (8, "A", 76, "Cutting crime", "the passive (all forms); have something done"),
    (8, "B", 80, "Fake news", "reporting verbs"),
    (9, "A", 86, "Good business?", "clauses of contrast and purpose"),
    (9, "B", 90, "Super cities", "uncountable and plural nouns"),
    (10, "A", 96, "Science fact, science-fiction", "quantifiers: all, every, both, etc."),
    (10, "B", 100, "Free speech", "articles"),
]

# Extra sections (book_page, title)
EXTRAS = [
    (14, "Colloquial English 1"),
    (24, "Revise and Check 1&2"),
    (34, "Colloquial English 2&3"),
    (44, "Revise and Check 3&4"),
    (54, "Colloquial English 4&5"),
    (64, "Revise and Check 5&6"),
    (74, "Colloquial English 6&7"),
    (84, "Revise and Check 7&8"),
    (94, "Colloquial English 8&9"),
    (104, "Revise and Check 9&10"),
]

BACK_MATTER = {
    "Communication": 106, "Writing": 115, "Listening": 122,
    "Grammar Bank": 132, "Vocabulary Bank": 152, "Appendix": 164,
    "Irregular verbs": 165, "Sound Bank": 166,
}


def lesson_record(f, sec, page, title, grammar):
    return {
        "id": f"EF4e-UpperInt-{f}{sec}",
        "course": "English File 4e Upper-Intermediate",
        "cefr": "B2",
        "file": f, "section": sec,
        "title": title, "grammar": grammar,
        "book_page": page, "pdf_page": page + OFFSET,
        "ocr_text": f"pipeline/output/SB/page_{page + OFFSET:03}.txt",
    }


def main():
    structure = {
        "lessons": [lesson_record(*l) for l in LESSONS],
        "extras": [{"title": t, "book_page": p, "pdf_page": p + OFFSET} for p, t in EXTRAS],
        "back_matter": {k: {"book_page": v, "pdf_page": v + OFFSET} for k, v in BACK_MATTER.items()},
        "page_offset": OFFSET,
        "files_total": 10,
    }
    out = os.path.join(os.path.dirname(__file__), "output", "SB_structure.json")
    json.dump(structure, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"Wrote {out}")
    print(f"Lessons: {len(structure['lessons'])}, extras: {len(structure['extras'])}")


if __name__ == "__main__":
    main()
