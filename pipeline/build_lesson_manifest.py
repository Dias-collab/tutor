"""
Build a per-lesson manifest linking each lesson to:
  - its scanned page images (the actual book photos)
  - the audio tracks referenced ON those pages (parsed from OCR cues like "2.9 Listen")

No transcription needed: audio is played in-place from the original MP3.

Output: pipeline/output/lesson_manifest.json
"""
import glob, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "pipeline", "output")
PAGES = os.path.join(ROOT, "assets", "pages", "SB")
AUDIO_DIR = os.path.join(
    ROOT, "English File Upper-Intermediate", "English File Upper-Intermediate",
    "English File 4th Upper-Intermediate_Audio", "English File 4th Upper-Intermediate_Audio",
    "English File 4th Upper-Intermediate_SB Audio",
)

struct = json.load(open(os.path.join(OUT, "SB_structure.json"), encoding="utf-8"))
OFFSET = struct["page_offset"]
WB_PAGES = os.path.join(ROOT, "assets", "pages", "WB")
VIDEO_DIR = os.path.join(ROOT, "English File Upper-Intermediate", "English File Upper-Intermediate",
                         "English File 4th Upper-Intermediate_Video",
                         "English File 4th Upper-Intermediate_Video")

# Flat video registry (id -> relative path), referenced by lessons.
_video_reg = {}


def _reg_video(path):
    rel = os.path.relpath(path, ROOT).replace("\\", "/")
    vid = str(len(_video_reg))
    _video_reg[vid] = rel
    return vid


def videos_for(file_no, section):
    """Match Listening (exact lesson) and Colloquial English (file pair) videos."""
    out = []
    for root, _, files in os.walk(VIDEO_DIR):
        for f in sorted(files):
            if not f.lower().endswith(".mp4"):
                continue
            low = f.lower()
            full = os.path.join(root, f)
            # Listening video tagged with exact lesson, e.g. "_2B_"
            if f"_{file_no}{section.lower()}_" in low and "listening" in low:
                out.append({"id": _reg_video(full), "type": "listening",
                            "label": "🎬 Listening: " + f.split(f"{file_no}{section}_")[-1]
                            .replace(".mp4", "").replace("_", " ")})
            # Colloquial English conversation for the file pair (main file only, not extracts)
            elif ("_ce" in low and "conversation" in low and "extract" not in low):
                m = re.search(r"_ce(\d+)(?:&(\d+))?_", low)
                if m and str(file_no) in [g for g in m.groups() if g]:
                    out.append({"id": _reg_video(full), "type": "colloquial",
                                "label": "🎬 Colloquial English (живая речь)"})
    return out

# Workbook start page per lesson (PDF page ~= printed page; from WB contents).
# pdf-страница начала урока в Workbook. Печатный номер = pdf - WB_PRINTED_OFFSET.
# File-открывашка идёт на странице перед первым упражнением (для "A"-уроков включаем её).
WB_START = {
    "1A": 5, "1B": 7, "2A": 12, "2B": 15, "3A": 18, "3B": 21, "4A": 26, "4B": 29,
    "5A": 32, "5B": 35, "6A": 40, "6B": 43, "7A": 46, "7B": 49, "8A": 54, "8B": 57,
    "9A": 60, "9B": 63, "10A": 68, "10B": 71,
}
WB_PRINTED_OFFSET = 1
WB_ORDER = list(WB_START.keys())


def wb_pages_for(file_no, section):
    key = f"{file_no}{section}"
    if key not in WB_START:
        return []
    start = WB_START[key]
    i = WB_ORDER.index(key)
    end = WB_START[WB_ORDER[i + 1]] if i + 1 < len(WB_ORDER) else 76
    pages = []
    for p in range(start, end):
        hits = glob.glob(os.path.join(WB_PAGES, f"page_{p:03}.*"))
        if hits:
            pages.append({"wb_page": p, "printed": p - WB_PRINTED_OFFSET,
                          "image": os.path.relpath(hits[0], ROOT).replace("\\", "/")})
    return pages

# anchors sorted to compute each lesson's page span
anchors = sorted([(l["pdf_page"], l) for l in struct["lessons"]]
                 + [(e["pdf_page"], None) for e in struct["extras"]]
                 + [(b["pdf_page"], None) for b in struct["back_matter"].values()],
                 key=lambda x: x[0])


def span_end(start):
    for p, _ in anchors:
        if p > start:
            return p
    return 171


def mp3_for(file_no, track):
    name = f"EF4e_UpperInt_SB_{file_no}.{int(track):02}.mp3"
    path = os.path.join(AUDIO_DIR, name)
    return name if os.path.exists(path) else None


def audio_cues_on_page(pdf_page, file_no):
    """Find File.track cues on a page that belong to this File."""
    txt_path = os.path.join(OUT, "SB", f"page_{pdf_page:03}.txt")
    if not os.path.exists(txt_path):
        return []
    txt = open(txt_path, encoding="utf-8").read()
    found = []
    for m in re.finditer(r"\b(\d{1,2})\.(\d{1,2})\b", txt):
        f, t = int(m.group(1)), int(m.group(2))
        if f == file_no:
            mp3 = mp3_for(f, t)
            if mp3:
                found.append({"cue": f"{f}.{t:02}", "mp3": mp3})
    # dedupe preserving order
    seen, uniq = set(), []
    for a in found:
        if a["cue"] not in seen:
            seen.add(a["cue"]); uniq.append(a)
    return uniq


def page_image(pdf_page):
    hits = glob.glob(os.path.join(PAGES, f"page_{pdf_page:03}.*"))
    return os.path.relpath(hits[0], ROOT).replace("\\", "/") if hits else None


manifest = []
for l in struct["lessons"]:
    start = l["pdf_page"]
    end = span_end(start)
    pages = list(range(start, end))
    audio = []
    for p in pages:
        for a in audio_cues_on_page(p, l["file"]):
            audio.append({**a, "pdf_page": p, "book_page": p - OFFSET})
    manifest.append({
        "id": l["id"], "file": l["file"], "section": l["section"],
        "title": l["title"], "grammar": l["grammar"], "cefr": l["cefr"],
        "book_pages": [p - OFFSET for p in pages],
        "page_images": [page_image(p) for p in pages if page_image(p)],
        "ocr_pages": [f"pipeline/output/SB/page_{p:03}.txt" for p in pages],
        "audio": audio,
        "workbook": wb_pages_for(l["file"], l["section"]),
        "video": videos_for(l["file"], l["section"]),
    })

json.dump(manifest, open(os.path.join(OUT, "lesson_manifest.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
json.dump(_video_reg, open(os.path.join(OUT, "video_index.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print(f"Wrote lesson_manifest.json — {len(manifest)} lessons, {len(_video_reg)} videos registered")
for l in manifest[:3]:
    print(f"  {l['id']} {l['title']!r}: pages {l['book_pages']}, "
          f"{len(l['page_images'])} imgs, {len(l['audio'])} audio cues")
