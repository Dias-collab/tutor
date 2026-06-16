"""
Local learning server for the interactive English File textbook.

Serves the lesson viewer and provides:
  GET  /                -> web/index.html
  GET  /manifest        -> lesson_manifest.json
  GET  /page/<name>     -> scanned book page image (the photos)
  GET  /audio/<name>    -> original MP3 (played in the moment, no transcription)
  POST /api/tutor       -> RAG + configured LLM grounded answer

Run:  python server.py   then open http://localhost:8000
"""
import json, os, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "agents"))
import tutor     # reuse retrieval + configured LLM
import exercise  # exercise generation + grading
import coach     # lesson guide ("ведущий")
import book_exercise  # real Workbook answer key
import methodology  # placement / roadmap / gap analysis
import vocab as vocab_agent  # word translation + example (cached)
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import profile   # learner progress store

OUT = os.path.join(ROOT, "pipeline", "output")
_VOCAB = json.load(open(os.path.join(OUT, "vocab.json"), encoding="utf-8")) \
    if os.path.exists(os.path.join(OUT, "vocab.json")) else {}
PAGES = os.path.join(ROOT, "assets", "pages", "SB")
AUDIO = os.path.join(ROOT, "English File Upper-Intermediate", "English File Upper-Intermediate",
                     "English File 4th Upper-Intermediate_Audio",
                     "English File 4th Upper-Intermediate_Audio",
                     "English File 4th Upper-Intermediate_SB Audio")

MIME = {".jpeg": "image/jpeg", ".jpg": "image/jpeg", ".png": "image/png", ".mp3": "audio/mpeg",
        ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript",
        ".json": "application/json", ".svg": "image/svg+xml", ".mp4": "video/mp4"}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(204, b"")

    def _video(self, vid):
        reg = json.load(open(os.path.join(OUT, "video_index.json"), encoding="utf-8"))
        rel = reg.get(vid)
        if not rel:
            return self._send(404, b'{"error":"video not found"}')
        path = os.path.join(ROOT, rel.replace("/", os.sep))
        size = os.path.getsize(path)
        rng = self.headers.get("Range")
        start, end = 0, size - 1
        if rng and rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            start = int(a) if a else 0
            end = int(b) if b else size - 1
        end = min(end, size - 1)
        length = end - start + 1
        with open(path, "rb") as f:
            f.seek(start)
            data = f.read(length)
        self.send_response(206 if rng else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if rng:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def _file(self, path):
        if not os.path.exists(path):
            return self._send(404, b'{"error":"not found"}')
        ext = os.path.splitext(path)[1].lower()
        with open(path, "rb") as f:
            data = f.read()
        self._send(200, data, MIME.get(ext, "application/octet-stream"))

    def do_GET(self):
        p = unquote(self.path.split("?")[0])
        if p == "/":
            return self._file(os.path.join(ROOT, "web", "index.html"))
        if p == "/manifest":
            return self._file(os.path.join(OUT, "lesson_manifest.json"))
        if p == "/api/progress":
            return self._send(200, json.dumps(profile.summary(), ensure_ascii=False).encode())
        if p.startswith("/page/"):
            return self._file(os.path.join(PAGES, os.path.basename(p)))
        if p.startswith("/wb/"):
            return self._file(os.path.join(ROOT, "assets", "pages", "WB", os.path.basename(p)))
        if p.startswith("/wbans/"):
            return self._file(os.path.join(ROOT, "assets", "pages", "WB_ANS", os.path.basename(p)))
        if p.startswith("/dest/"):
            import glob as _g
            hits = _g.glob(os.path.join(ROOT, "assets", "pages", "DEST",
                                        f"page_{int(os.path.basename(p)):03}.*"))
            return self._file(hits[0]) if hits else self._send(404, b'{"error":"no page"}')
        if p.startswith("/video/"):
            return self._video(os.path.basename(p))
        if p.startswith("/audio/"):
            return self._file(os.path.join(AUDIO, os.path.basename(p)))
        self._send(404, b'{"error":"not found"}')

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n)
        if self.path == "/api/speak":
            return self._speak(raw)
        req = json.loads(raw or b"{}")
        try:
            if self.path == "/api/tutor":
                return self._tutor(req)
            if self.path == "/api/exercise":
                return self._exercise(req)
            if self.path == "/api/grade":
                return self._grade(req)
            if self.path == "/api/coach":
                return self._send(200, json.dumps(coach.plan(req.get("lesson", {})),
                                                  ensure_ascii=False).encode())
            if self.path == "/api/progress":
                return self._send(200, json.dumps(profile.summary(), ensure_ascii=False).encode())
            if self.path == "/api/review":
                return self._review(req)
            if self.path == "/api/placement":
                return self._send(200, json.dumps(
                    {"questions": methodology.generate_placement()}, ensure_ascii=False).encode())
            if self.path == "/api/placement_submit":
                return self._placement_submit(req)
            if self.path == "/api/methodology":
                sp = profile.skill_profile()
                return self._send(200, json.dumps({
                    "level": profile.summary().get("level"),
                    "skill_profile": sp,
                    "roadmap": methodology.build_roadmap(sp),
                    "gaps": methodology.gap_analysis(sp, profile.summary().get("recent_errors")),
                }, ensure_ascii=False).encode())
            if self.path == "/api/wb_answers":
                return self._send(200, json.dumps(
                    book_exercise.wb_answers(int(req.get("wb_page", 0))),
                    ensure_ascii=False).encode())
            if self.path == "/api/lesson_test":
                ex = exercise.generate(req.get("lesson", ""), int(req.get("n", 5)))
                return self._send(200, json.dumps({"exercises": ex}, ensure_ascii=False).encode())
            if self.path == "/api/complete_test":
                return self._send(200, json.dumps(profile.complete_lesson(
                    req.get("lesson_id", ""), int(req.get("correct", 0)),
                    int(req.get("total", 0))), ensure_ascii=False).encode())
            if self.path == "/api/vocab":
                fn = str(req.get("file", ""))
                return self._send(200, json.dumps({"file": fn, "words": _VOCAB.get(fn, [])},
                                                  ensure_ascii=False).encode())
            if self.path == "/api/define":
                return self._send(200, json.dumps(vocab_agent.define(req.get("word", "")),
                                                  ensure_ascii=False).encode())
            if self.path == "/api/vocab_mark":
                return self._send(200, json.dumps(
                    profile.mark_vocab(req.get("word", ""), req.get("status", "")),
                    ensure_ascii=False).encode())
            if self.path == "/api/speak_tasks":
                return self._speak_tasks(req)
        except Exception as e:
            return self._send(200, json.dumps({"error": str(e)}).encode())
        self._send(404, b'{"error":"not found"}')

    def _tutor(self, req):
        q = req.get("question", "").strip()
        if not q:
            return self._send(400, b'{"error":"empty question"}')
        chunks = tutor.retrieve(q, 5)
        context = "\n\n".join(f"[{i+1}] SOURCE: {c}\n{d}" for i, (c, d) in enumerate(chunks))
        try:
            answer = tutor.ask_ollama(tutor.SYSTEM,
                                      f"Course excerpts:\n{context}\n\nLearner's question: {q}")
        except Exception as e:
            answer = f"(LLM error: {e}. Check TUTOR_BACKEND / GEMINI_API_KEY / Ollama.)"
        self._send(200, json.dumps({"answer": answer,
                                    "sources": [c for c, _ in chunks]}, ensure_ascii=False).encode())

    def _exercise(self, req):
        lesson = req.get("lesson", "").strip()
        n = int(req.get("n", 15))
        ex = exercise.generate(lesson, n, fresh=bool(req.get("fresh")))
        self._send(200, json.dumps({"exercises": ex}, ensure_ascii=False).encode())

    def _speak_tasks(self, req):
        """Short English sentences to read aloud, grounded in the lesson."""
        lesson = req.get("lesson", "")
        prompt = (f"Write 4 short, natural English sentences (6-12 words) an Upper-Intermediate "
                  f"learner can read aloud to practise the lesson '{lesson}'. "
                  f'Return STRICT JSON: {{"sentences":["...","..."]}}')
        try:
            import json as _j
            out = _j.loads(exercise._ollama("Return only JSON.", prompt))
            sents = out.get("sentences", [])
        except Exception:
            sents = []
        self._send(200, json.dumps({"sentences": sents}, ensure_ascii=False).encode())

    def _speak(self, raw):
        import tempfile
        import speaking
        target = unquote(self.headers.get("X-Target", ""))
        tmp = tempfile.NamedTemporaryFile(suffix=".webm", delete=False)
        tmp.write(raw); tmp.close()
        lesson_title = unquote(self.headers.get("X-Lesson", ""))
        try:
            spoken = speaking.transcribe(tmp.name)
            result = speaking.score(target, spoken)
            profile.record("", lesson_title, "Произношение", result["accuracy"] >= 70,
                           target, spoken, target)
        except Exception as e:
            result = {"error": f"Не удалось распознать: {e}"}
        finally:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass
        self._send(200, json.dumps(result, ensure_ascii=False).encode())

    def _placement_submit(self, req):
        """results = [{topic_id, correct}] -> aggregate -> skill profile + level + roadmap."""
        agg = {}
        for r in req.get("results", []):
            t = agg.setdefault(r.get("topic_id"), {"correct": 0, "total": 0})
            t["total"] += 1
            t["correct"] += 1 if r.get("correct") else 0
        agg.pop(None, None)
        sp = profile.apply_placement(agg)
        level = methodology.level_from(sp)
        profile.set_level(level)
        self._send(200, json.dumps({"level": level, "skill_profile": sp,
                                    "roadmap": methodology.build_roadmap(sp)},
                                   ensure_ascii=False).encode())

    def _review(self, req):
        """SRS: generate exercises targeting the learner's weakest topic."""
        s = profile.summary()
        weak = s.get("weak", [])
        topic = req.get("topic") or (weak[0]["topic"] if weak else "")
        if not topic:
            return self._send(200, json.dumps({"exercises": [], "topic": None}).encode())
        ex = exercise.generate(topic, int(req.get("n", 5)))
        self._send(200, json.dumps({"exercises": ex, "topic": topic}, ensure_ascii=False).encode())

    def _grade(self, req):
        ex = req.get("exercise", {})
        verdict = exercise.grade(ex, req.get("answer", ""))
        prog = profile.record(
            req.get("lesson_id", ""), req.get("lesson_title", ""), req.get("grammar", ""),
            bool(verdict.get("correct")), ex.get("prompt", ""),
            req.get("answer", ""), ex.get("answer", ""))
        verdict["progress"] = prog
        self._send(200, json.dumps(verdict, ensure_ascii=False).encode())

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("Textbook server on http://localhost:8000  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
