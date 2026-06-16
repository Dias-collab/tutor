"""
Build the B2 topic taxonomy from the course structure.
Each topic = one grammar focus, linked to its English File lesson(s) and a Destination B2 hint.

Output: pipeline/output/topics.json
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "pipeline", "output")

# Short topic name + Destination B2 area per English File lesson grammar.
TOPIC_NAME = {
    "1A": ("Question formation", "Questions"),
    "1B": ("Auxiliary verbs & substitution", "Auxiliaries"),
    "2A": ("Present perfect simple & continuous", "Present perfect"),
    "2B": ("Adjectives as nouns; adjective order", "Adjectives"),
    "3A": ("Narrative tenses & past perfect", "Past tenses"),
    "3B": ("Position of adverbs", "Adverbs"),
    "4A": ("Future perfect & continuous", "Future forms"),
    "4B": ("Conditionals (zero/first) & future time", "Conditionals 0/1"),
    "5A": ("Unreal conditionals (2nd/3rd)", "Conditionals 2/3"),
    "5B": ("wish / if only", "Wish"),
    "6A": ("used to / be used to / get used to", "used to"),
    "6B": ("Gerunds & infinitives", "-ing / to-inf"),
    "7A": ("Past modals (must have, etc.)", "Modals"),
    "7B": ("Verbs of the senses", "Senses"),
    "8A": ("The passive (all forms)", "Passive"),
    "8B": ("Reporting verbs / reported speech", "Reported speech"),
    "9A": ("Clauses of contrast & purpose", "Linkers"),
    "9B": ("Uncountable & plural nouns", "Nouns"),
    "10A": ("Quantifiers (all, every, both…)", "Quantifiers"),
    "10B": ("Articles", "Articles"),
}


# EF topic -> Destination B2 grammar unit number (None = нет прямого грам. юнита)
DEST_UNIT = {
    "1A": 19, "1B": 19, "2A": 1, "2B": None, "3A": 3, "3B": None, "4A": 5, "4B": 9,
    "5A": 9, "5B": 9, "6A": 3, "6B": 17, "7A": 13, "7B": None, "8A": 15, "8B": 21,
    "9A": 25, "9B": 7, "10A": 7, "10B": 7,
}
# Destination grammar unit -> start PDF page (exercises)
UNIT_PAGE = {1: 10, 3: 20, 5: 34, 7: 46, 9: 58, 11: 68, 13: 82, 15: 96,
             17: 110, 19: 122, 21: 134, 23: 146, 25: 158, 27: 170}


def main():
    struct = json.load(open(os.path.join(OUT, "SB_structure.json"), encoding="utf-8"))
    topics = []
    for l in struct["lessons"]:
        key = f"{l['file']}{l['section']}"
        name, dest = TOPIC_NAME.get(key, (l["grammar"], ""))
        topics.append({
            "id": f"T-{key}",
            "title": name,
            "grammar": l["grammar"],
            "lesson": l["id"],
            "file": l["file"], "section": l["section"],
            "destination_b2": dest,
            "dest_unit": DEST_UNIT.get(key),
            "dest_page": UNIT_PAGE.get(DEST_UNIT.get(key)),
        })
    json.dump(topics, open(os.path.join(OUT, "topics.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(f"Wrote topics.json — {len(topics)} topics")


if __name__ == "__main__":
    main()
