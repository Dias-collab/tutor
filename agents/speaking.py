"""
Speaking / pronunciation agent (local, faster-whisper).

transcribe(path) -> recognized English text.
score(target, spoken) -> {accuracy, transcript, words:[{w, ok}]} comparing the learner's
speech to the target sentence word by word.

Model loads once (base, int8 CPU). First call downloads ~150MB.
"""
import os, re, sys, difflib

_MODEL = None


def _model():
    global _MODEL
    if _MODEL is None:
        from faster_whisper import WhisperModel
        _MODEL = WhisperModel("base", device="cpu", compute_type="int8")
    return _MODEL


def transcribe(path):
    segs, _ = _model().transcribe(path, language="en")
    return " ".join(s.text for s in segs).strip()


def _norm(s):
    return re.sub(r"[^a-z' ]", " ", s.lower()).split()


def score(target, spoken):
    t, s = _norm(target), _norm(spoken)
    sm = difflib.SequenceMatcher(a=t, b=s)
    matched = set()
    for blk in sm.get_matching_blocks():
        for i in range(blk.size):
            matched.add(blk.a + i)
    words = [{"w": w, "ok": i in matched} for i, w in enumerate(t)]
    # accuracy = share of target words correctly read
    accuracy = round(100 * len(matched) / len(t)) if t else 0
    return {"accuracy": accuracy, "transcript": spoken, "words": words}


if __name__ == "__main__":
    txt = transcribe(sys.argv[1])
    print("transcript:", txt)
    if len(sys.argv) > 2:
        print(score(sys.argv[2], txt))
