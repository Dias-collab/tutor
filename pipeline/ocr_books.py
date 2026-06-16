"""
OCR scanned English File books -> structured per-page text.

Renders each PDF page via PyMuPDF at an upscaled DPI and runs Tesseract.
Output: one .txt per page + a combined .md per book in pipeline/output/.

Usage:
    python pipeline/ocr_books.py "<book.pdf>" --tag SB [--start 0 --end 170]
"""
import argparse, io, os, sys
import fitz
import pytesseract
from PIL import Image

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "pipeline", "output")
SCALE = 2.2  # ~210 dpi from 96 dpi source -> good Tesseract accuracy


def ocr_page(page):
    pix = page.get_pixmap(matrix=fitz.Matrix(SCALE, SCALE))
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    return pytesseract.image_to_string(img, lang="eng").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--tag", required=True, help="short label, e.g. SB / WB / ANS")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--end", type=int, default=None)
    args = ap.parse_args()

    doc = fitz.open(args.pdf)
    end = args.end if args.end is not None else doc.page_count
    book_dir = os.path.join(OUT, args.tag)
    os.makedirs(book_dir, exist_ok=True)

    combined = []
    for pno in range(args.start, end):
        txt = ocr_page(doc[pno])
        page_no = pno + 1
        with open(os.path.join(book_dir, f"page_{page_no:03}.txt"), "w", encoding="utf-8") as f:
            f.write(txt)
        combined.append(f"\n\n<!-- ===== {args.tag} page {page_no} ===== -->\n\n{txt}")
        sys.stdout.write(f"  [{args.tag}] page {page_no}/{end}  ({len(txt)} chars)\n")
        sys.stdout.flush()

    with open(os.path.join(OUT, f"{args.tag}_full.md"), "w", encoding="utf-8") as f:
        f.write("".join(combined))
    print(f"\nDone: {args.tag} -> {book_dir} and {args.tag}_full.md")


if __name__ == "__main__":
    main()
