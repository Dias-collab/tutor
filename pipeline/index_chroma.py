"""
Build the RAG index over English File Upper-Intermediate into the local vector store.

- Assigns each OCR'd Student's Book page to its lesson (File/section).
- Chunks page text, attaches metadata, embeds into pipeline/output/store/.
- Also indexes text-layer Mindmaps, plus OCR'd Workbook and Answer Key.

Run:   python pipeline/index_chroma.py
Query: python pipeline/index_chroma.py --query "how do I form questions"
"""
import argparse, glob, json, os, re
import fitz
from vectorstore import Builder, Store

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "pipeline", "output")
SB_TXT = os.path.join(OUT, "SB")
MINDMAPS = os.path.join(
    ROOT, "English File Upper-Intermediate", "English File Upper-Intermediate",
    "English File 4th Upper-Intermediate_Materials",
    "English File 4th Upper-Intermediate_Materials",
)


def page_to_lesson_map(struct):
    anchors = [(l["pdf_page"], l) for l in struct["lessons"]]
    for e in struct["extras"]:
        anchors.append((e["pdf_page"], {"id": e["title"], "title": e["title"],
                                        "file": None, "section": None, "grammar": ""}))
    for name, bm in struct["back_matter"].items():
        anchors.append((bm["pdf_page"], {"id": name, "title": name,
                                         "file": None, "section": None, "grammar": ""}))
    anchors.sort(key=lambda x: x[0])
    mapping = {}
    for i, (start, meta) in enumerate(anchors):
        end = anchors[i + 1][0] if i + 1 < len(anchors) else 171
        for p in range(start, end):
            mapping[p] = meta
    return mapping


def chunk_text(text, size=900, overlap=150):
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        return []
    chunks, i = [], 0
    while i < len(text):
        chunks.append(text[i:i + size])
        i += size - overlap
    return chunks


def index_student_book(b, struct):
    pmap = page_to_lesson_map(struct)
    n = 0
    for path in sorted(glob.glob(os.path.join(SB_TXT, "page_*.txt"))):
        pdf_page = int(re.search(r"page_(\d+)", path).group(1))
        text = open(path, encoding="utf-8").read()
        meta = pmap.get(pdf_page, {"id": "matter", "title": "", "file": None,
                                   "section": None, "grammar": ""})
        for chunk in chunk_text(text):
            b.add(chunk, {
                "source": "Student's Book", "title": meta.get("title", "") or "",
                "file": meta.get("file") or 0, "section": meta.get("section") or "",
                "grammar": meta.get("grammar", "") or "",
                "pdf_page": pdf_page, "book_page": pdf_page - struct["page_offset"]})
            n += 1
    return n


def index_mindmaps(b):
    n = 0
    for path in glob.glob(os.path.join(MINDMAPS, "**", "*.pdf"), recursive=True):
        if "unlocked" not in path.lower():
            continue
        name = os.path.basename(path)
        m = re.search(r"File\s*(\d+)", name)
        file_no = int(m.group(1)) if m else 0
        text = "".join(p.get_text() for p in fitz.open(path))
        for chunk in chunk_text(text):
            b.add(chunk, {"source": "Mindmap", "title": name, "file": file_no,
                          "section": "", "grammar": "", "pdf_page": 0, "book_page": 0})
            n += 1
    return n


def index_simple_book(b, tag, label):
    n = 0
    for path in sorted(glob.glob(os.path.join(OUT, tag, "page_*.txt"))):
        page = int(re.search(r"page_(\d+)", path).group(1))
        for chunk in chunk_text(open(path, encoding="utf-8").read()):
            b.add(chunk, {"source": label, "title": label, "file": 0, "section": "",
                          "grammar": "", "pdf_page": page, "book_page": page})
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--query")
    args = ap.parse_args()

    if args.query:
        for doc, meta, dist in Store().query(args.query, 4):
            print(f"\n[{dist:.3f}] {meta['source']} | {meta['title']} "
                  f"(File {meta['file']}{meta['section']})  p.{meta['book_page']}")
            print("  " + doc[:280].replace("\n", " "))
        return

    struct = json.load(open(os.path.join(OUT, "SB_structure.json"), encoding="utf-8"))
    b = Builder()
    n_sb = index_student_book(b, struct)
    n_mm = index_mindmaps(b)
    n_wb = index_simple_book(b, "WB", "Workbook") if os.path.isdir(os.path.join(OUT, "WB")) else 0
    n_an = index_simple_book(b, "ANS", "Answer Key") if os.path.isdir(os.path.join(OUT, "ANS")) else 0
    total = b.save()
    print(f"Indexed: SB={n_sb}, Mindmap={n_mm}, Workbook={n_wb}, Answers={n_an}, total={total}")


if __name__ == "__main__":
    main()
