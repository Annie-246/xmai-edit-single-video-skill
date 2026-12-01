"""Shared helpers: project layout, ffmpeg/ffprobe, text normalisation."""
import json
import os
import re
import subprocess
import unicodedata

FILLERS = {"ờ", "ừ", "ừm", "à", "ơ", "ầm", "ưm", "ờm", "hmm", "um", "uh", "ahh", "ah"}


def proj_paths(proj):
    p = os.path.abspath(proj)
    return {
        "root": p,
        "work": os.path.join(p, "work"),
        "out": os.path.join(p, "out"),
        "meta": os.path.join(p, "work", "project.json"),
        "words": os.path.join(p, "work", "words.json"),
        "wav": os.path.join(p, "work", "audio16k.wav"),
        "cut": os.path.join(p, "work", "cut.json"),
        "edits": os.path.join(p, "work", "edits.json"),
        "plan": os.path.join(p, "work", "plan.md"),
        "proxy": os.path.join(p, "work", "proxy.mp4"),
        "cut_mp4": os.path.join(p, "1_cat_tho.mp4"),
        "review": os.path.join(p, "review.html"),
    }


def load_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def run(cmd):
    subprocess.run(cmd, check=True)


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "format=duration:stream=codec_type,width,height,r_frame_rate",
                          "-of", "json", path], capture_output=True, text=True, check=True).stdout
    j = json.loads(out)
    v = next((s for s in j["streams"] if s.get("codec_type") == "video"), {})
    num, den = (v.get("r_frame_rate", "30/1").split("/") + ["1"])[:2]
    return {"dur": float(j["format"]["duration"]), "w": v.get("width"), "h": v.get("height"),
            "fps": float(num) / float(den or 1)}


def strip_accents(s):
    s = s.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm_token(w):
    """Comparable token: lowercase, no punctuation, no diacritics (whisper often mis-tones)."""
    w = re.sub(r"[^\w]", "", w.lower(), flags=re.UNICODE)
    return strip_accents(w)


def tokens(text):
    return [t for t in (norm_token(x) for x in text.split()) if t]


def clean_script(text):
    """Strip markdown, return list of sentences (script units)."""
    text = re.sub(r"^\s*#.*$", "", text, flags=re.M)          # headings
    text = re.sub(r"[*_`>#]", "", text)
    parts = re.split(r"(?<=[.?!…])\s+|\n+", text)
    return [p.strip() for p in parts if len(tokens(p)) >= 1]
