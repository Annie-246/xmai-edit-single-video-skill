"""CapCut round-trip for the rough cut.
export_cut: draft "<name> · bản cắt" = source clips cut at the keep-intervals + rough captions.
read_cut:   after the user re-cuts that draft, read its main video track back as source intervals."""
import json
import os
import subprocess
import sys

import capcut_export as CE
from common import load_json, proj_paths

SUFFIX = " · bản cắt"


def capcut_running():
    if sys.platform != "win32":
        return False
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq CapCut.exe"], capture_output=True, text=True).stdout
    return "CapCut.exe" in out


def caption_chunks(words, max_chars=30):
    out, cur = [], []
    for w in words:
        txt = " ".join(x["w"] for x in cur + [w])
        brk = cur and (len(txt) > max_chars or w["s"] - cur[-1]["e"] > 0.35)
        if brk:
            out.append(cur); cur = []
        cur.append(w)
        if w["w"][-1:] in ".?!,":
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


def _captions(c, W, H):
    caps = []
    for ch in caption_chunks(c["words"]):
        s = ch[0]["s"]
        e = ch[-1]["e"]
        caps.append({"text": " ".join(x["w"] for x in ch).strip(" ,"), "start": round(s, 3),
                     "dur": round(max(0.3, e - s), 3),
                     "transform": {"x": W / 2, "y": H * 0.72, "scale": 1},
                     "style": {"family": "Inter", "weight": 700, "size": 7, "color": "#FFFFFF",
                               "align": "center", "max_width": 0.8, "stroke": {"color": "#000000", "width": 0.08}}})
    for k in range(len(caps) - 1):                  # no overlap between consecutive captions
        caps[k]["dur"] = round(min(caps[k]["dur"], caps[k + 1]["start"] - caps[k]["start"]), 3)
    return caps


def _write(c, name, clips, with_subs=True):
    if capcut_running():
        sys.exit("CapCut đang mở — nhờ người dùng thoát hẳn CapCut rồi chạy lại.")
    W, H = c["w"], c["h"]
    tracks = [{"type": "video", "name": "Video", "clips": clips}]
    if with_subs:
        tracks.append({"type": "text", "name": "Phụ đề", "clips": _captions(c, W, H)})
    edit = {"name": name, "canvas": {"width": W, "height": H, "fps": round(c["fps"])}, "tracks": tracks}
    folder = CE.write_draft(edit, name, CE.DEFAULT_DRAFTS)
    print("Bản nháp CapCut:", folder)
    return folder


def export_cut(proj, name):
    c = load_json(proj_paths(proj)["cut"])
    clips, t = [], 0.0
    for a, b in c["intervals"]:
        clips.append({"src": c["source"], "in": a, "start": round(t, 3), "dur": round(b - a, 3),
                      "transform": {"x": c["w"] / 2, "y": c["h"] / 2, "scale": 1}})
        t += b - a
    return _write(c, name + SUFFIX, clips)


def export_final(proj, video, name, with_subs=True):
    """Fallback when the style skill writes no edit.json: finished video + editable rough captions."""
    from common import probe
    c = load_json(proj_paths(proj)["cut"])
    d = probe(video)["dur"]
    clips = [{"src": os.path.abspath(video), "in": 0, "start": 0, "dur": round(d, 3),
              "transform": {"x": c["w"] / 2, "y": c["h"] / 2, "scale": 1}}]
    return _write(c, name, clips, with_subs)


def read_cut(proj, name):
    if capcut_running():
        sys.exit("CapCut đang mở — nhờ người dùng thoát hẳn CapCut (để CapCut lưu bản nháp) rồi chạy lại.")
    P = proj_paths(proj)
    src = os.path.normcase(os.path.abspath(load_json(P["meta"])["source"]))
    folder = os.path.join(CE.DEFAULT_DRAFTS, name if os.path.isdir(os.path.join(CE.DEFAULT_DRAFTS, name))
                          else name + SUFFIX)
    d = json.load(open(os.path.join(folder, "draft_content.json"), encoding="utf-8"))
    mats = {m["id"]: os.path.normcase(os.path.abspath(m.get("path", ""))) for m in d["materials"]["videos"]}
    segs = []
    for tr in d["tracks"]:
        if tr.get("type") != "video":
            continue
        for sg in tr["segments"]:
            if mats.get(sg["material_id"]) != src:
                continue
            if abs(float(sg.get("speed", 1) or 1) - 1) > 1e-3:
                print("Cảnh báo: có đoạn đổi tốc độ trong CapCut — bản dựng giữ tốc độ gốc.")
            s = sg["source_timerange"]
            segs.append((sg["target_timerange"]["start"], s["start"] / 1e6, (s["start"] + s["duration"]) / 1e6))
        if segs:
            break                                   # first video track holding the source = main track
    if not segs:
        sys.exit(f"Không thấy video gốc trong bản nháp '{folder}'.")
    segs.sort()
    print(f"Đọc {len(segs)} đoạn từ CapCut.")
    return [[round(a, 3), round(b, 3)] for _, a, b in segs]
