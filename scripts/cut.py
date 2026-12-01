"""Decide which words to keep, turn them into keep-intervals, render the cut.

Decision order (each dropped word gets a reason, see work/plan.md):
  1. Restarts (no script needed). At every break — a pause >= 0.45 s or a self-talk marker such as
     "ok rồi" — look at the first words spoken after it. If they repeat words said just before the break,
     the speaker went back: drop from that earlier point through the break. 1-2 dangling words between
     the previous pause and that point go too ("Và... nhưng mà cái điểm mà... ok rồi").
  2. Self-talk markers standing alone ("ok rồi", "nói lại", "lại nhé") -> dropped.
  3. Immediate repeats of 2-4 words -> first copy dropped. One-word doubles ("rất rất") are emphasis: kept.
  4. Isolated fillers (ờ, à, ừm...) -> dropped.
  4b. "ok" / "ok rồi" / "ok thì" opening a phrase -> dropped.
  5. Script (optional) only CHECKS: kept speech matching no script sentence is flagged; script sentences
     missing from the kept speech are listed in plan.md.
  6. Manual overrides from work/edits.json (review page / `xmai.py sua`) win over everything.
"""
import difflib
import re
import wave

import numpy as np

from common import FILLERS, norm_token, tokens, probe, run

SENT_END = re.compile(r"[.?!…]$")
MARKERS = [("ok", "roi"), ("okay", "roi"), ("oke", "roi"), ("noi", "lai"), ("lai", "nhe"), ("ok",), ("okay",)]
FILL = {norm_token(f) for f in FILLERS}
OPENERS = {norm_token(w) for w in ("ok", "okay", "oke", "oki")}
OPENER_TAIL = {norm_token(w) for w in ("rồi", "thì")}
BREAK_GAP = 0.45


def _ratio(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def _gap(words, j):
    """Silence after word j."""
    return words[j + 1]["s"] - words[j]["e"] if j + 1 < len(words) else 9.0


# ---------------------------------------------------------------- restarts
def _markers(words, wt):
    """{start: (end, alone)} for self-talk markers ("ok rồi"...). Whisper stretches words over pauses, so a
    marker counts as a break even without a measured gap; `alone` = pause/punctuation on both sides."""
    out = {}
    for j in range(len(words)):
        for m in MARKERS:
            k = j + len(m) - 1
            if k < len(wt) and tuple(wt[j:k + 1]) == m:
                before = j == 0 or _gap(words, j - 1) >= 0.2 or words[j - 1]["w"][-1:] in ".,!?…"
                after = _gap(words, k) >= 0.2 or words[k]["w"][-1:] in ".,!?…"
                out[j] = (k, bool(before and after))
                break
    return out


def restarts(words, wt):
    """List of (start, end, why) word ranges to drop."""
    marks = _markers(words, wt)
    drops = []
    for b in range(len(words) - 1):
        marker_end = marks[b + 1][0] if b + 1 in marks else None
        if _gap(words, b) < BREAK_GAP and marker_end is None:
            continue
        a = (marker_end + 1) if marker_end is not None else b + 1
        while a < len(words) and (wt[a] in FILL or a in marks):
            a = marks[a][0] + 1 if a in marks else a + 1
        nxt = wt[a:a + 6]
        if len(nxt) < 2:
            continue
        need = 2 if marker_end is not None else 3
        best = None
        for j in range(b, max(-1, b - 40), -1):              # most recent occurrence first
            if words[b]["e"] - words[j]["s"] > 15:
                break
            if b - j + 1 < need or wt[j:j + need] != nxt[:need]:
                continue
            seg = wt[j:b + 1]
            if _ratio(seg, wt[a:a + len(seg)]) >= 0.6 or (marker_end is not None and len(seg) <= 6):
                best = j
                break
        if best is None:
            continue
        q = best                                             # start of the phrase holding `best`
        while q > 0 and _gap(words, q - 1) < 0.3 and not SENT_END.search(words[q - 1]["w"]):
            q -= 1
        if best - q <= 2:                                    # 1-2 dangling words before it go too
            best = q
        while best > 0 and words[best - 1]["w"].endswith(("...", "…")) and len(tokens(words[best - 1]["w"])) == 1                 and (best < 2 or words[best - 2]["w"][-1:] not in "…"):
            best -= 1                                        # a trailing-off word ("Và...") before the restart
            break
        drops.append((best, marker_end if marker_end is not None else b, "nói lại / nói hỏng"))
    for j, (k, alone) in marks.items():
        if alone:
            drops.append((j, k, "tự nói với mình"))
    return drops


# ---------------------------------------------------------------- script check
def _best_take(wt, st, lo=0):
    n = len(st)
    best = None
    sset = set(st)
    for j in range(lo, len(wt)):
        if wt[j] not in sset:
            continue
        for L in range(max(1, int(n * 0.6)), int(n * 1.5) + 2):
            if j + L > len(wt):
                break
            r = _ratio(wt[j:j + L], st)
            if best is None or r > best[2]:
                best = (j, j + L - 1, r)
    return best


def script_check(words, st, sentences, thr=0.55):
    """Tag kept words with their script sentence; flag kept speech the script does not contain."""
    kept = [w for w in words if st[w["i"]]["keep"]]
    kt = [norm_token(w["w"]) for w in kept]
    pos = 0
    for i, s in enumerate(sentences):
        t = _best_take(kt, tokens(s), max(0, pos - 5))
        if t and t[2] >= thr:
            for k in range(t[0], t[1] + 1):
                st[kept[k]["i"]]["sent"] = i
            pos = t[1] + 1
    run_ = []
    for w in kept + [None]:
        if w is None or st[w["i"]]["sent"] is not None or (run_ and w["s"] - run_[-1]["e"] >= 0.6):
            if len(run_) >= 3:
                for x in run_:
                    st[x["i"]]["flag"] = "ngoài kịch bản – đang GIỮ, nghe lại"
            run_ = []
        if w is not None and st[w["i"]]["sent"] is None:
            run_.append(w)


# ---------------------------------------------------------------- decisions
def decide(words, sentences=None, overrides=None):
    """Return per-word dict: keep(bool), why(str), sent(int|None), flag(str|None), chunk(int)."""
    st = {w["i"]: {"keep": True, "why": "", "sent": None, "flag": None, "chunk": 0} for w in words}
    wt = [norm_token(w["w"]) for w in words]

    def drop(a, b, why):
        for k in range(a, b + 1):
            if st[k]["keep"]:
                st[k].update(keep=False, why=why)

    for a, b, why in restarts(words, wt):
        drop(a, b, why)
    kept = [w["i"] for w in words if st[w["i"]]["keep"]]
    k = 0
    while k < len(kept):                                     # immediate repeats of 2-4 words
        for m in (4, 3, 2):
            if (k + 2 * m <= len(kept) and [wt[x] for x in kept[k:k + m]] == [wt[x] for x in kept[k + m:k + 2 * m]]
                    # a repeat across a sentence end is two sentences, not a stutter
                    and not SENT_END.search(words[kept[k + m - 1]]["w"])):
                for x in kept[k:k + m]:
                    st[x].update(keep=False, why="lặp từ")
                k += m - 1
                break
        k += 1
    for j in range(len(words)):                              # "ok (rồi / thì)" opening a phrase
        if wt[j] in OPENERS and (j == 0 or _gap(words, j - 1) >= 0.15 or not st[j - 1]["keep"]
                                 or SENT_END.search(words[j - 1]["w"])):
            drop(j, j, "ok mở đầu câu")
            if j + 1 < len(words) and wt[j + 1] in OPENER_TAIL:
                drop(j + 1, j + 1, "ok mở đầu câu")
    for j, w in enumerate(words):                            # isolated fillers
        if wt[j] in FILL:
            gb = w["s"] - words[j - 1]["e"] if j else 1
            if gb >= 0.12 or _gap(words, j) >= 0.12:
                drop(j, j, "từ đệm")
    for i in (overrides or {}).get("drop", []):
        if i in st:
            st[i].update(keep=False, why="người dùng bỏ")
    for i in (overrides or {}).get("keep", []):
        if i in st:
            st[i].update(keep=True, why="", flag=None)
    if sentences:
        script_check(words, st, sentences)
    cid = 0                                                  # display / pause groups
    for j, w in enumerate(words):
        if j:
            p = words[j - 1]
            if w["s"] - p["e"] >= 0.30 or SENT_END.search(p["w"]) or st[j]["keep"] != st[j - 1]["keep"]:
                cid += 1
        st[w["i"]]["chunk"] = cid
    return st


# ---------------------------------------------------------------- intervals
class Energy:
    def __init__(self, wav_path):
        w = wave.open(wav_path)
        sr = w.getframerate()
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        hop = sr // 200                                            # 5 ms frames
        n = len(a) // hop
        self.db = 20 * np.log10(np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
        self.step = hop / sr

    def quietest(self, lo, hi):
        i0, i1 = max(0, int(lo / self.step)), min(len(self.db), int(hi / self.step) + 1)
        if i1 <= i0:
            return (lo + hi) / 2
        return (i0 + int(np.argmin(self.db[i0:i1]))) * self.step


def intervals(words, st, energy, dur, pause=0.22, sent_pause=0.32, lead=0.04, tail=0.06):
    """Keep-intervals (source seconds). Silence between kept words is shrunk to `pause`
    (`sent_pause` at sentence ends); cut points snap to the quietest 5 ms inside the gap
    without ever entering a word (lead/tail guards)."""
    kept = [w for w in words if st[w["i"]]["keep"]]
    if not kept:
        return []
    out = [[max(0.0, kept[0]["s"] - lead - 0.10), None]]
    for a, b in zip(kept, kept[1:]):
        adjacent = b["i"] == a["i"] + 1
        allow = sent_pause if (SENT_END.search(a["w"]) or st[a["i"]]["chunk"] != st[b["i"]]["chunk"]) else pause
        gap = b["s"] - a["e"]
        if adjacent and gap <= allow:
            continue
        # end of a: half the allowed pause after its tail, but stop before any dropped word
        hard_end = words[a["i"] + 1]["s"] if not adjacent else b["s"]
        hard_start = words[b["i"] - 1]["e"] if not adjacent else a["e"]
        e = min(a["e"] + max(tail, allow / 2), max(a["e"] + tail, hard_end - 0.01))
        s = max(b["s"] - max(lead, allow / 2), min(b["s"] - lead, hard_start + 0.01))
        if e - a["e"] > tail + 0.03:
            e = energy.quietest(max(a["e"] + tail, e - 0.06), min(e + 0.03, hard_end - 0.01))
        if b["s"] - s > lead + 0.03:
            s = energy.quietest(max(s - 0.03, hard_start + 0.01), min(b["s"] - lead, s + 0.06))
        if s <= e:                                    # gap too small to cut cleanly: keep it whole
            continue
        out[-1][1] = e
        out.append([s, None])
    out[-1][1] = min(dur, kept[-1]["e"] + 0.25)
    return [[round(a, 3), round(b, 3)] for a, b in out if b - a > 0.05]


def remap(words, st, ivs, fixes=None):
    """Kept words with timeline (cut) times. Words whose midpoint falls outside every interval are dropped."""
    out, offs, acc = [], [], 0.0
    for a, b in ivs:
        offs.append(acc)
        acc += b - a
    j = 0
    for w in words:
        if not st[w["i"]]["keep"]:
            continue
        mid = (w["s"] + w["e"]) / 2
        while j < len(ivs) and ivs[j][1] < mid:
            j += 1
        if j == len(ivs) or ivs[j][0] > mid:
            continue
        a, b = ivs[j]
        txt = (fixes or {}).get(str(w["i"]), w["w"])
        out.append({"i": w["i"], "w": txt, "s": round(offs[j] + max(w["s"], a) - a, 3),
                    "e": round(offs[j] + min(w["e"], b) - a, 3), "sent": st[w["i"]]["sent"]})
    return out, acc


# ---------------------------------------------------------------- render
def render(src, ivs, out_mp4, script, fade=0.01, height=None, crf=18):
    """Concat keep-intervals with 10 ms audio fades at every join."""
    lines = []
    for k, (a, b) in enumerate(ivs):
        d = b - a
        lines.append(f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{k}];")
        lines.append(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,"
                     f"afade=t=in:d={fade},afade=t=out:st={max(0, d - fade):.3f}:d={fade}[a{k}];")
    pairs = "".join(f"[v{k}][a{k}]" for k in range(len(ivs)))
    scale = f",scale=-2:{height}" if height else ""
    lines.append(f"{pairs}concat=n={len(ivs)}:v=1:a=1[vc][ac];[vc]format=yuv420p{scale}[vo]")
    with open(script, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    run(["ffmpeg", "-v", "error", "-y", "-i", src, "-/filter_complex", script,     # ffmpeg >= 7.1 syntax
         "-map", "[vo]", "-map", "[ac]", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out_mp4])
    return probe(out_mp4)["dur"]
