"""Export an edit.json (Edit Studio format) to a native CapCut desktop draft.

Every CapCut object is cloned from exemplars harvested from the user's own
drafts (assets/capcut_templates.json, see capcut_harvest.py); we only set the
fields we control. Animations are written as keyframes (no effect cache needed),
so the result stays fully editable in CapCut.

Usage:
  python capcut_export.py edit.json [--name "Draft name"] [--drafts DIR] [--no-register]
CapCut should be closed while exporting (it rewrites root_meta_info.json on exit).
"""
import argparse
import copy
import hashlib
import json
import math
import os
import shutil
import subprocess
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")
LOCAL = os.environ.get("LOCALAPPDATA", "")
DEFAULT_DRAFTS = os.path.join(LOCAL, "CapCut", "User Data", "Projects", "com.lveditor.draft")
US = 1_000_000
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
KF_TYPES = {"x": "KFTypePositionX", "y": "KFTypePositionY", "scale": ("KFTypeScaleX", "KFTypeScaleY"),
            "alpha": "KFTypeAlpha", "rotation": "KFTypeRotation"}
ALIGN = {"left": 0, "center": 1, "right": 2}


_FONTS = None


def resolve_font(family, weight=None):
    """Studio font family + weight -> static TTF path (nearest weight), or None."""
    global _FONTS
    if not family:
        return None
    if _FONTS is None:
        p = os.path.join(ASSETS, "fonts.json")
        _FONTS = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    f = _FONTS.get(family)
    if not f:
        return None
    ws = sorted(int(w) for w in f["weights"])
    w = min(ws, key=lambda x: abs(x - int(weight or 700)))
    path = f["weights"][str(w)]
    return path if os.path.isabs(path) else os.path.join(ASSETS, path)


def uid():
    return str(uuid.uuid4()).upper()


def us(sec):
    return int(round(float(sec) * US))


def hex_rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return [round(int(h[i:i + 2], 16) / 255, 6) for i in (0, 2, 4)]


def u16len(s):
    return len(s.encode("utf-16-le")) // 2


def probe(path):
    """Return (duration_us, width, height, has_audio) via ffprobe."""
    ext = os.path.splitext(path)[1].lower()
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "format=duration:stream=codec_type,width,height", "-of", "json", path],
                         capture_output=True, text=True, encoding="utf-8")
    info = json.loads(out.stdout or "{}")
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    dur = float(info.get("format", {}).get("duration") or 0)
    if ext in IMAGE_EXT:
        dur = 10800.0  # CapCut stores photos as 3 h
    return us(dur), v.get("width", 0), v.get("height", 0), has_audio


# ---------- coordinates ----------
class Canvas:
    def __init__(self, c):
        self.w, self.h, self.fps = c.get("width", 1080), c.get("height", 1920), c.get("fps", 30)

    def nx(self, px):  # canvas px (left origin) -> CapCut half-width units
        return (float(px) - self.w / 2) / (self.w / 2)

    def ny(self, py):  # canvas px (top origin) -> CapCut half-height units, y up
        return (self.h / 2 - float(py)) / (self.h / 2)


# ---------- keyframes ----------
EASE = {
    "linear": lambda t: t,
    "out": lambda t: 1 - (1 - t) ** 3,
    "in": lambda t: t ** 3,
    "inout": lambda t: 4 * t ** 3 if t < .5 else 1 - (-2 * t + 2) ** 3 / 2,
    "back": lambda t: 1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2,
}


def sample(points, ease, step):
    """points [[t_sec, value], ...] -> densified linear keyframes approximating ease."""
    points = sorted(points)
    out = [points[0]]
    f = EASE.get(ease or "linear", EASE["linear"])
    for (t0, v0), (t1, v1) in zip(points, points[1:]):
        flat = abs(v1 - v0) < 1e-9
        n = 1 if flat or f is EASE["linear"] else max(1, int(math.ceil((t1 - t0) / step)))
        for i in range(1, n + 1):
            k = i / n
            out.append([t0 + (t1 - t0) * k, v0 + (v1 - v0) * f(k)])
    return out


def kf_block(prop, pts):
    return {"id": uid(), "material_id": "", "property_type": prop, "keyframe_list": [
        {"id": uid(), "curveType": "Line", "time_offset": us(t), "left_control": {"x": 0.0, "y": 0.0},
         "right_control": {"x": 0.0, "y": 0.0}, "values": [round(v, 6)], "string_value": "", "graphID": ""}
        for t, v in pts]}


def preset_keyframes(clip, base, dur):
    """Turn anim_in / anim_out presets into keyframe tracks (all values in edit units)."""
    kf = {}

    def add(prop, pts):
        kf.setdefault(prop, []).extend(pts)

    for side in ("anim_in", "anim_out"):
        a = clip.get(side)
        if not a:
            continue
        d = float(a.get("dur", 0.3))
        p = a.get("preset", "fade")
        t0, t1 = (0, d) if side == "anim_in" else (dur - d, dur)
        rev = side == "anim_out"
        seq = lambda a_, b_: [[t0, b_], [t1, a_]] if rev else [[t0, a_], [t1, b_]]
        sc, y, x = base["scale"], base["y"], base["x"]
        if p in ("fade", "pop", "slide_up", "slide_down", "zoom_in", "zoom_out", "bounce", "slide_left", "slide_right"):
            add("alpha", seq(0.0, base["alpha"]))
        if p == "pop":
            add("scale", seq(sc * 0.6, sc))
        elif p == "bounce":
            pts = [[t0, sc * 0.3], [t0 + d * .6, sc * 1.12], [t0 + d * .8, sc * .96], [t1, sc]]
            add("scale", pts if not rev else [[t0, sc], [t1, sc * 0.3]])
        elif p == "zoom_in":
            add("scale", seq(sc * 1.35, sc))
        elif p == "zoom_out":
            add("scale", seq(sc * 0.75, sc))
        elif p == "slide_up":
            add("y", seq(y + a.get("dist", 80), y))
        elif p == "slide_down":
            add("y", seq(y - a.get("dist", 80), y))
        elif p == "slide_left":
            add("x", seq(x + a.get("dist", 120), x))
        elif p == "slide_right":
            add("x", seq(x - a.get("dist", 120), x))
        ease = a.get("ease", "back" if p == "pop" and not rev else "out")
        eases = clip.setdefault("_ease", {})
        for prop in kf:
            eases.setdefault(prop, "out" if prop == "alpha" else ease)
    return kf


def build_keyframes(clip, canvas, base, dur, fps):
    step = 2 / fps  # sample every 2 frames
    tracks = preset_keyframes(clip, base, dur)
    for prop, pts in (clip.get("keyframes") or {}).items():
        tracks.setdefault(prop, []).extend(pts)
    blocks = []
    for prop, pts in tracks.items():
        if prop not in KF_TYPES or not pts:
            continue
        pts = sorted({round(t, 4): v for t, v in pts}.items())
        pts = [[t, v] for t, v in pts]
        ease = (clip.get("_ease") or {}).get(prop, clip.get("ease", "out"))
        pts = sample(pts, ease, step) if len(pts) > 1 else pts
        if prop == "alpha":
            pts = [[t, min(1.0, max(0.0, v))] for t, v in pts]
        elif prop == "x":
            pts = [[t, canvas.nx(v)] for t, v in pts]
        elif prop == "y":
            pts = [[t, canvas.ny(v)] for t, v in pts]
        types = KF_TYPES[prop]
        for ty in (types if isinstance(types, tuple) else (types,)):
            blocks.append(kf_block(ty, pts))
    return blocks


# ---------- builder ----------
class Draft:
    def __init__(self, edit, tpl):
        self.edit, self.tpl = edit, tpl
        self.canvas = Canvas(edit.get("canvas", {}))
        self.d = copy.deepcopy(tpl["top"])
        self.m = self.d["materials"]
        self.media = {}  # path -> video/audio material id (reuse)
        self.end = 0
        self.imports = []

    def mat(self, kind, **over):
        o = copy.deepcopy(self.tpl["materials"][kind])
        o["id"] = uid()
        o.update(over)
        self.m.setdefault(kind, []).append(o)
        return o

    def seg(self, ttype, material_id, refs, start, dur, src=None, clip=None, volume=1.0, speed=1.0):
        s = copy.deepcopy(self.tpl["segments"]["video" if ttype == "video" else ttype])
        s.update({"id": uid(), "material_id": material_id, "extra_material_refs": refs,
                  "target_timerange": {"start": start, "duration": dur},
                  "source_timerange": src, "volume": volume, "last_nonzero_volume": volume or 1.0,
                  "speed": speed, "common_keyframes": [], "keyframe_refs": []})
        if clip is not None:
            s["clip"] = clip
        self.end = max(self.end, start + dur)
        return s

    def clip_obj(self, c, default_y=None):
        t = c.get("transform", {})
        base = {"x": t.get("x", self.canvas.w / 2), "y": t.get("y", default_y if default_y is not None else self.canvas.h / 2),
                "scale": t.get("scale", 1.0), "alpha": t.get("alpha", 1.0), "rotation": t.get("rotation", 0.0)}
        clip = {"scale": {"x": base["scale"], "y": base["scale"]}, "rotation": base["rotation"], "rotation3d": [],
                "transform": {"x": self.canvas.nx(base["x"]), "y": self.canvas.ny(base["y"])},
                "flip": {"vertical": bool(t.get("flip_v")), "horizontal": bool(t.get("flip_h"))},
                "alpha": base["alpha"]}
        return clip, base

    def media_material(self, path):
        path = os.path.abspath(path).replace("\\", "/")
        if path in self.media:
            return self.media[path]
        dur, w, h, has_audio = probe(path)
        ext = os.path.splitext(path)[1].lower()
        name = os.path.basename(path)
        if ext in AUDIO_EXT:
            o = self.mat("audios", type="extract_music", name=os.path.splitext(name)[0], path=path,
                         duration=dur, video_id="", local_material_id=str(uuid.uuid4()),
                         unique_id=hashlib.md5(path.encode()).hexdigest())
            meta = "music"
        else:
            src = self.tpl["photo"] if ext in IMAGE_EXT and self.tpl.get("photo") else self.tpl["materials"]["videos"]
            o = copy.deepcopy(src)
            o.update({"id": uid(), "type": "photo" if ext in IMAGE_EXT else "video", "path": path,
                      "duration": dur, "width": w, "height": h, "has_audio": has_audio,
                      "material_name": name, "local_material_id": str(uuid.uuid4()),
                      "unique_id": hashlib.md5(path.encode()).hexdigest(), "media_path": ""})
            self.m.setdefault("videos", []).append(o)
            meta = "photo" if ext in IMAGE_EXT else "video"
        self.imports.append({"path": path, "dur": dur, "w": w, "h": h, "meta": meta, "name": name})
        self.media[path] = o
        return o

    # ----- per track type -----
    def video_clip(self, c):
        mat = self.media_material(c["src"])
        start, dur, speed = us(c.get("start", 0)), us(c["dur"]), float(c.get("speed", 1.0))
        src = {"start": us(c.get("in", 0)), "duration": int(dur * speed)}
        refs = [self.mat(k)["id"] for k in ("speeds", "placeholder_infos", "canvases",
                                           "sound_channel_mappings", "material_colors", "vocal_separations")]
        self.m["speeds"][-1]["speed"] = speed
        clip, base = self.clip_obj(c)
        s = self.seg("video", mat["id"], refs, start, dur, src, clip, float(c.get("volume", 1.0)), speed)
        s["common_keyframes"] = build_keyframes(c, self.canvas, base, c["dur"], self.canvas.fps)
        return s

    def audio_clip(self, c):
        mat = self.media_material(c["src"])
        start, dur = us(c.get("start", 0)), us(c["dur"])
        refs = [self.mat(k)["id"] for k in ("speeds", "placeholder_infos", "beats",
                                           "sound_channel_mappings", "vocal_separations")]
        if c.get("fade_in") or c.get("fade_out"):
            refs.append(self.mat("audio_fades", fade_in_duration=us(c.get("fade_in", 0)),
                                 fade_out_duration=us(c.get("fade_out", 0)))["id"])
        return self.seg("audio", mat["id"], refs, start, dur, {"start": us(c.get("in", 0)), "duration": dur},
                        None, float(c.get("volume", 1.0)))

    def text_clip(self, c):
        st = c.get("style", {})
        text = c["text"]
        font = st.get("font") or resolve_font(st.get("family"), st.get("weight")) or self.default_font()
        size = float(st.get("size", 8))

        def style_run(a, b, o):
            color = o.get("color", st.get("color", "#ffffff"))
            run = {"fill": {"alpha": 1.0, "content": {"render_type": "solid",
                                                      "solid": {"alpha": 1.0, "color": hex_rgb(color)}}},
                   "range": [a, b], "size": float(o.get("size", size)), "bold": bool(o.get("bold", st.get("bold", False))),
                   "italic": bool(o.get("italic", st.get("italic", False))),
                   "underline": bool(o.get("underline", st.get("underline", False))),
                   "font": {"id": "", "path": o.get("font") or resolve_font(o.get("family", st.get("family")),
                                                                          o.get("weight")) or font}}
            stroke = o.get("stroke", st.get("stroke"))
            if stroke:
                run["strokes"] = [{"alpha": 1.0, "width": float(stroke.get("width", 0.08)), "content": {
                    "render_type": "solid", "solid": {"alpha": 1.0, "color": hex_rgb(stroke.get("color", "#000000"))}}}]
            return run

        # rich-text ranges (keyword highlight); ranges use UTF-16 offsets
        runs, pos = [], 0
        for r in sorted(st.get("ranges", []), key=lambda r: r["start"]):
            a, b = r["start"], r["end"]
            if a > pos:
                runs.append(style_run(u16len(text[:pos]), u16len(text[:a]), {}))
            runs.append(style_run(u16len(text[:a]), u16len(text[:b]), r))
            pos = b
        if pos < len(text) or not runs:
            runs.append(style_run(u16len(text[:pos]), u16len(text), {}))

        sh, bg = st.get("shadow"), st.get("background")
        color = st.get("color", "#ffffff")
        mat = self.mat("texts", content=json.dumps({"styles": runs, "text": text}, ensure_ascii=False),
                       font_path=font, font_id="", font_resource_id="", font_size=size, text_color=color,
                       alignment=ALIGN.get(st.get("align", "center"), 1),
                       letter_spacing=float(st.get("letter_spacing", 0)),
                       line_spacing=float(st.get("line_spacing", 0.02)),
                       line_max_width=float(st.get("max_width", 0.86)),
                       bold_width=0.008 if st.get("bold") else 0.0, italic_degree=10 if st.get("italic") else 0,
                       underline=bool(st.get("underline")), is_rich_text=len(runs) > 1,
                       has_shadow=bool(sh), use_effect_default_color=False,
                       border_color=(st.get("stroke") or {}).get("color", "#000000"),
                       border_width=float((st.get("stroke") or {}).get("width", 0.0)))
        if sh:
            ang = float(sh.get("angle", -45))
            mat.update({"shadow_color": sh.get("color", "#000000"), "shadow_alpha": float(sh.get("alpha", 0.9)),
                        "shadow_smoothing": float(sh.get("smoothing", 0.45)),
                        "shadow_distance": float(sh.get("distance", 5)), "shadow_angle": ang,
                        "shadow_point": {"x": math.cos(math.radians(ang)) * 0.9, "y": math.sin(math.radians(ang)) * 0.9}})
        if bg:
            mat.update({"background_color": bg.get("color", "#000000"), "background_alpha": float(bg.get("alpha", 1.0)),
                        "background_style": 1, "background_round_radius": float(bg.get("radius", 0.0)),
                        "background_width": float(bg.get("pad_x", 0.14)), "background_height": float(bg.get("pad_y", 0.14))})
        anim = self.mat("material_animations", animations=[])
        clip, base = self.clip_obj(c, default_y=self.canvas.h * 0.72)
        s = self.seg("text", mat["id"], [anim["id"]], us(c.get("start", 0)), us(c["dur"]), None, clip)
        s["common_keyframes"] = build_keyframes(c, self.canvas, base, c["dur"], self.canvas.fps)
        return s

    def default_font(self):
        sys_font = os.path.join(LOCAL, "CapCut", "Apps")
        try:
            ver = sorted(os.listdir(sys_font))[-1]
            p = os.path.join(sys_font, ver, "Resources", "Font", "SystemFont", "CapCutSansText-Bold.otf")
            if os.path.exists(p):
                return p.replace("\\", "/")
        except OSError:
            pass
        return "C:/Windows/Fonts/segoeuib.ttf"

    def build(self):
        tracks = []
        visible = [tr for tr in self.edit["tracks"] if not tr.get("hidden") and tr.get("clips")]
        for i, tr in enumerate(visible):
            ttype = tr["type"]
            if tr.get("muted"):
                tr = {**tr, "clips": [{**c, "volume": 0} for c in tr["clips"]]}
            fn = {"video": self.video_clip, "text": self.text_clip, "audio": self.audio_clip}[ttype]
            t = copy.deepcopy(self.tpl["tracks"][ttype])
            t.update({"id": uid(), "name": tr.get("name", ""), "is_default_name": not tr.get("name"),
                      "attribute": 0, "flag": 0})
            segs = [fn(c) for c in sorted(tr["clips"], key=lambda c: c.get("start", 0))]
            base = {"video": 0, "audio": 0, "text": 14000}[ttype]
            for j, s in enumerate(segs):
                s["track_render_index"] = i
                s["render_index"] = base + i * 10 + j if ttype != "audio" else 0
            t["segments"] = segs
            tracks.append(t)
        self.d["tracks"] = tracks
        self.d["id"] = uid()
        self.d["duration"] = self.end
        self.d["fps"] = float(self.canvas.fps)
        self.d["name"] = ""
        self.d["canvas_config"] = {"ratio": "original", "width": self.canvas.w, "height": self.canvas.h,
                                   "background": None}
        return self.d


def write_draft(edit, name, drafts_root, register=True):
    raw = open(os.path.join(ASSETS, "capcut_templates.json"), encoding="utf-8").read()
    tpl = json.loads(raw.replace("%LOCALAPPDATA%", os.environ.get("LOCALAPPDATA", "").replace("\\", "/")))
    dr = Draft(edit, tpl)
    content = dr.build()
    folder = os.path.join(drafts_root, name)
    if os.path.exists(folder):
        bak = folder + time.strftime(" (bak %Y%m%d-%H%M%S)")
        shutil.move(folder, bak)
        print("existing draft moved to", bak)
    tid = content["id"]
    os.makedirs(os.path.join(folder, "Timelines", tid), exist_ok=True)
    bundle_fonts(content, folder)
    dump = lambda p, o: json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    dump(os.path.join(folder, "draft_content.json"), content)
    dump(os.path.join(folder, "Timelines", tid, "draft_content.json"), content)
    now_us = int(time.time() * US)
    dump(os.path.join(folder, "Timelines", "project.json"), {
        "config": {"color_space": -1, "hdr_vivid": False, "mixed_track_mode_on": False,
                   "render_index_track_mode_on": False, "use_float_render": False},
        "create_time": now_us, "id": uid(), "main_timeline_id": tid,
        "timelines": [{"create_time": now_us, "id": tid, "is_marked_delete": False, "name": "Timeline 01",
                       "update_time": now_us}], "update_time": now_us, "version": 0})
    dump(os.path.join(folder, "timeline_layout.json"), {"dockItems": [{"dockIndex": 0, "ratio": 1, "timelineIds": [tid],
                                                                       "timelineNames": ["Timeline 01"]}],
                                                       "layoutOrientation": 1})
    open(os.path.join(folder, "draft_settings"), "w").write(
        f"[General]\ndraft_create_time={int(time.time())}\ndraft_last_edit_time={int(time.time())}\n"
        "real_edit_seconds=0\nreal_edit_keys=0\ncloud_last_modify_platform=windows\n")
    fold = folder.replace("\\", "/")
    root = drafts_root.replace("\\", "/")
    draft_id = uid()
    meta = {
        "cloud_draft_cover": False, "cloud_draft_sync": False, "draft_cover": "draft_cover.jpg",
        "draft_fold_path": fold, "draft_id": draft_id, "draft_name": name, "draft_root_path": root,
        "draft_new_version": "", "draft_is_from_deeplink": "false", "draft_need_rename_folder": False,
        "draft_materials_copied_info": [], "draft_segment_extra_info": [], "draft_type": "",
        "draft_timeline_materials_size_": 0, "draft_removable_storage_device": "",
        "tm_draft_create": now_us, "tm_draft_modified": now_us, "tm_draft_removed": 0,
        "tm_duration": content["duration"],
        "draft_materials": [{"type": 0, "value": [{
            "create_time": int(time.time()), "duration": m["dur"], "extra_info": m["name"], "file_Path": m["path"],
            "height": m["h"], "width": m["w"], "id": str(uuid.uuid4()), "import_time": int(time.time()),
            "import_time_ms": now_us, "item_source": 1, "md5": "", "metetype": m["meta"],
            "roughcut_time_range": {"duration": m["dur"], "start": 0}, "sub_time_range": {"duration": -1, "start": -1},
            "type": 0} for m in dr.imports]}] + [{"type": t, "value": []} for t in (1, 2, 3, 6, 7, 8)],
    }
    dump(os.path.join(folder, "draft_meta_info.json"), meta)
    cover = edit.get("cover")
    if cover and os.path.exists(cover):
        shutil.copy(cover, os.path.join(folder, "draft_cover.jpg"))
    if register:
        register_root(drafts_root, fold, name, draft_id, content["duration"], now_us)
    return folder


def bundle_fonts(content, folder):
    """Copy every font file a text uses into <draft>/fonts and point the draft at the copies,
    so the draft keeps its fonts when the folder is copied to another machine."""
    fdir = os.path.join(folder, "fonts")
    done = {}

    def local(p):
        if not p or not os.path.exists(p):
            return p
        if p not in done:
            os.makedirs(fdir, exist_ok=True)
            dst = os.path.join(fdir, os.path.basename(p))
            if not os.path.exists(dst):
                shutil.copy(p, dst)
            done[p] = dst.replace("\\", "/")
        return done[p]

    for t in content["materials"].get("texts", []):
        t["font_path"] = local(t.get("font_path"))
        c = json.loads(t["content"])
        for run in c.get("styles", []):
            if run.get("font", {}).get("path"):
                run["font"]["path"] = local(run["font"]["path"])
        t["content"] = json.dumps(c, ensure_ascii=False)
    return len(done)


def register_root(drafts_root, fold, name, draft_id, duration, now_us):
    p = os.path.join(drafts_root, "root_meta_info.json")
    if not os.path.exists(p):
        return
    shutil.copy(p, p + ".edit-studio.bak")
    r = json.load(open(p, encoding="utf-8"))
    store = [e for e in r.get("all_draft_store", []) if e.get("draft_fold_path") != fold]
    tmpl = copy.deepcopy(r["all_draft_store"][0]) if r.get("all_draft_store") else {}
    tmpl.update({"draft_cover": fold + "\\draft_cover.jpg", "draft_fold_path": fold, "draft_id": draft_id,
                 "draft_json_file": fold + "\\draft_content.json", "draft_name": name,
                 "draft_root_path": drafts_root.replace("\\", "/"), "tm_draft_create": now_us,
                 "tm_draft_modified": now_us, "tm_duration": duration, "draft_timeline_materials_size": 0})
    store.insert(0, tmpl)
    r["all_draft_store"] = store
    json.dump(r, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("edit")
    ap.add_argument("--name")
    ap.add_argument("--drafts", default=DEFAULT_DRAFTS)
    ap.add_argument("--no-register", action="store_true")
    a = ap.parse_args()
    edit = json.load(open(a.edit, encoding="utf-8"))
    name = a.name or edit.get("name") or os.path.splitext(os.path.basename(a.edit))[0]
    folder = write_draft(edit, name, a.drafts, not a.no_register)
    print("CapCut draft written:", folder)


if __name__ == "__main__":
    main()
