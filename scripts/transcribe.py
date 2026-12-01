"""Word-level Vietnamese transcription with faster-whisper, one phrase at a time.

transcribe(src, wav, words_json, model, hint) -> list of {"i", "w", "s", "e", "p"}

Why per phrase: on a whole file whisper merges or silently skips retakes, false starts and a lone "ok rồi"
(even with condition_on_previous_text=False), so the cutter never sees them. The audio is therefore split
at pauses and every phrase is transcribed on its own.
"""
import os
import re
import wave

import numpy as np

from common import run, save_json

SR = 16000
MIN_SILENCE = 0.18          # a pause this long ends a phrase
MAX_CHARS_PER_SEC = 30      # more text than anyone can say = whisper hallucinating on noise


def extract_wav(src, wav):
    os.makedirs(os.path.dirname(wav), exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", "-i", src, "-map", "0:a:0", "-ac", "1", "-ar", "16000", wav])


def load_audio(wav):
    w = wave.open(wav)
    return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def split_phrases(audio):
    """[(start, end)] of voiced stretches. The threshold follows the recording's own noise floor."""
    hop, win = SR // 100, SR // 40
    db = np.array([20 * np.log10(np.sqrt(np.mean(audio[i:i + win] ** 2)) + 1e-9)
                   for i in range(0, max(1, len(audio) - win), hop)])
    floor, loud = np.percentile(db, 10), np.percentile(db, 95)
    voiced = db > max(floor + 0.4 * (loud - floor), loud - 30)
    gap = int(MIN_SILENCE * 100)
    out, i = [], 0
    while i < len(db):
        if not voiced[i]:
            i += 1
            continue
        j = last = i
        while j < len(db) and j - last < gap:
            if voiced[j]:
                last = j
            j += 1
        if last - i >= 8:
            out.append((i / 100, (last + 2) / 100))
        i = j
    return out


def is_noise(text, dur):
    """Text that cannot have been spoken in `dur` seconds, or one short group looping over and over."""
    toks = text.lower().split()
    grams = [tuple(toks[k:k + 3]) for k in range(len(toks) - 2)]
    looping = bool(grams) and max(grams.count(g) for g in set(grams)) >= 4
    return looping or len(text) / max(dur, 0.1) > MAX_CHARS_PER_SEC


def phrase_words(model, audio, a, b, hint=None):
    """Words of the phrase [a, b] with times on the full recording."""
    lo, hi = max(0.0, a - 0.08), b + 0.12
    segs, _ = model.transcribe(audio[int(lo * SR):int(hi * SR)], language="vi", beam_size=5, temperature=0.0,
                               word_timestamps=True, condition_on_previous_text=False, vad_filter=False,
                               initial_prompt=hint if b - a >= 1.5 else None)   # prompts leak into short clips
    words = []
    for seg in segs:
        for w in seg.words:
            t = w.word.strip()
            if t:
                s = min(max(lo + w.start, a), b - 0.02)
                e = max(min(lo + w.end, b), s + 0.02)
                words.append({"w": t, "s": round(s, 3), "e": round(e, 3), "p": round(w.probability, 3)})
    if words and is_noise(" ".join(w["w"] for w in words), b - a):
        return []
    # the phrase edges come from the audio itself, so they are more exact than whisper's
    if words:
        words[0]["s"] = round(a, 3)
        words[-1]["e"] = round(max(b, words[-1]["s"] + 0.02), 3)
    return words


def load_model(model="medium"):
    from faster_whisper import WhisperModel
    return WhisperModel(model, device="cpu", compute_type="int8")


def transcribe(src, wav, words_json, model="medium", hint=None):
    if not os.path.exists(wav):
        extract_wav(src, wav)
    audio = load_audio(wav)
    m = load_model(model)
    # the old "disfluency" opener is not needed per phrase and leaks into the text; keep only the names
    names = re.sub(r"^Ừm, à, ok rồi, nói lại\.\s*", "", hint or "").strip() or None
    words = []
    for a, b in split_phrases(audio):
        got = phrase_words(m, audio, a, b, names)
        print(f"[{a:7.2f}-{b:7.2f}] {' '.join(w['w'] for w in got) or '(tiếng ồn)'}", flush=True)
        for w in got:
            words.append({"i": len(words), **w})
    save_json(words_json, words)
    return words
