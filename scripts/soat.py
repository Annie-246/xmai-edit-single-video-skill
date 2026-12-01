"""Soát bản cắt bằng TAI: bóc băng lại chính 1_cat_tho.mp4 theo từng cụm và đánh dấu chỗ còn bẩn.

`xmai.py soat PROJ` -> work/soat_cat.md. Exit 1 khi còn chỗ phải nghe lại.
"""
import os

import transcribe as T
from common import norm_token, proj_paths

SELF_TALK = {norm_token(w) for w in ("ok", "okay", "oke", "oki")}


def flags_for(rows):
    """rows = [(start, end, text)] -> one list of warnings per row."""
    out = [[] for _ in rows]
    toks = [[norm_token(w) for w in text.split()] for _, _, text in rows]
    for i, (_, _, text) in enumerate(rows):
        t = toks[i]
        if SELF_TALK & set(t):
            out[i].append('còn chữ "ok"')
        if text.rstrip().endswith(("...", "…")):
            out[i].append("câu bỏ lửng")
        if 0 < len(t) <= 2:
            out[i].append("mẩu rời 1–2 chữ")
        for j in range(i + 1, min(i + 4, len(rows))):
            u = toks[j]
            if len(t) >= 3 and len(u) >= 3:
                shared = len(set(t) & set(u)) / min(len(set(t)), len(set(u)))
                if t[:3] == u[:3] or shared >= 0.7:
                    out[i].append(f"có thể được nói lại ở {rows[j][0]:.1f}s")
                    break
        for n in (4, 3):                                      # the same words twice inside one phrase
            grams = [tuple(t[k:k + n]) for k in range(len(t) - n + 1)]
            if any(g in grams[k + n:k + 3 * n] for k, g in enumerate(grams)):
                out[i].append("lặp cụm từ trong cùng câu")
                break
    return out


def soat(proj, model="medium"):
    P = proj_paths(proj)
    wav = os.path.join(P["work"], "soat_cat.wav")
    T.extract_wav(P["cut_mp4"], wav)
    audio, m = T.load_audio(wav), T.load_model(model)
    rows = []
    for a, b in T.split_phrases(audio):
        words = T.phrase_words(m, audio, a, b)
        if words:
            rows.append((a, b, " ".join(w["w"] for w in words)))
    marks = flags_for(rows)
    lines = ["# Soát bản cắt (nghe lại 1_cat_tho.mp4)", "",
             "Đọc HẾT các dòng, không chỉ dòng có ⚠ (máy không bắt được câu bỏ dở rồi đổi sang cách nói khác).", ""]
    for (a, b, text), f in zip(rows, marks):
        lines.append(f"- **{a:.1f}–{b:.1f}s** {text}" + (f"  ⚠ {'; '.join(f)}" if f else ""))
    path = os.path.join(P["work"], "soat_cat.md")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    bad = sum(1 for f in marks if f)
    print(f"{len(rows)} cụm, {bad} cụm cần nghe lại -> {path}")
    return bad
