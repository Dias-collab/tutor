"""
Extract vocabulary word lists from the (text-layer) Mindmap PDFs, grouped by File.

Output: pipeline/output/vocab.json  ->  {"2": [{"word": "...", "theme": "..."}], ...}
Used by the flashcard trainer.
"""
import glob, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MM = os.path.join(ROOT, "English File Upper-Intermediate", "English File Upper-Intermediate",
                  "English File 4th Upper-Intermediate_Materials",
                  "English File 4th Upper-Intermediate_Materials",
                  "English File 4th Upper-Intermediate_Mindmaps")
OUT = os.path.join(ROOT, "pipeline", "output", "vocab.json")

SKIP = ("file", "name", "photocopiable", "oxford", "english file", "mind map",
        "vocabulary", "adjectives to", "verb phrases", "the way", "phrases",
        "describe", "nouns", "words", "to describe")


def is_word(line):
    s = line.strip()
    if not s or any(b in s.lower() for b in SKIP):
        return False
    if re.search(r"[\d©–—:/]", s):
        return False
    toks = s.split()
    return 1 <= len(toks) <= 3 and len(s) <= 28 and re.fullmatch(r"[A-Za-z'’\- ]+", s)


def main():
    import fitz
    by_file = {}
    for path in glob.glob(os.path.join(MM, "*Complete-unlocked.pdf")):
        name = os.path.basename(path)
        m = re.search(r"File\s*(\d+)", name)
        if not m:
            continue
        file_no = m.group(1)
        tm = re.search(r"_Vocab_(.+?)_Complete", name)
        theme = tm.group(1) if tm else "Vocabulary"
        text = "".join(p.get_text() for p in fitz.open(path))
        words, seen = by_file.setdefault(file_no, []), {w["word"] for w in by_file.get(file_no, [])}
        for line in text.splitlines():
            if is_word(line):
                w = line.strip()
                if w.lower() not in {x.lower() for x in seen}:
                    words.append({"word": w, "theme": theme})
                    seen.add(w)
    json.dump(by_file, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"Wrote vocab.json — files: {sorted(by_file, key=int)}, "
          f"total words: {sum(len(v) for v in by_file.values())}")
    for f in sorted(by_file, key=int)[:2]:
        print(f"  File {f}: {[w['word'] for w in by_file[f][:8]]}")


if __name__ == "__main__":
    main()
