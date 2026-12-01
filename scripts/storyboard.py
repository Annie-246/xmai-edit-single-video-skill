"""Storyboard (page on localhost + JPG sheets for chat/phone).

Goal: people see how the finished video will look BEFORE it is rendered.

storyboard/scenes.json:
{
  "title": "Topview Film Studio 2.0",
  "style": {"name": "video-mau", "fonts": [{"family": "Saira", "role": "Tiêu đề", "weight": 900}],
            "colors": [{"hex": "#0B0B0F", "name": "nền"}, {"hex": "#FFD400", "name": "nhấn"}],
            "theme": {"bg": "#0B0B0F", "fg": "#F2F2F2", "accent": "#FFD400"}},   // theme optional: derived from colors
  "sfx_mode": "SFX gốc của agent" | "học từ video mẫu",
  "canvas": {"w": 1920, "h": 1080},              // optional: output frame when it differs from the footage
  "scenes": [{
    "at": 0.0, "dur": 6.0,                       // seconds on 1_cat_tho.mp4
    "type": "aroll" | "aroll+overlay" | "broll" | "graphic" | "screen" | "other",
    "title": "Hook",
    "loi": "spoken words", "hinh": "what is on screen", "chu": "on-screen text (font, colour, position)",
    "chuyen_dong": "animation + timing", "chuyen_canh": "transition in/out", "am_thanh": "SFX + rule code",
    "img": ["work/sb/01_mock.png"],              // mock stills of the finished frame; optional
    "clip": "work/sb/01.mp4",                    // optional low-res draft clip of a moving scene
    "clip_pending": true,                        // clip still rendering: the page polls and swaps it in
    "status": "ok" | "todo", "status_note": "...",
    "goc_at": 12.0                               // optional: time on 1_cat_tho.mp4 when the output timeline differs
  }],
  "audio": {"giong": "...", "nhac": "...", "sfx": "..."},
  "cau_hoi": ["question for the user", ...]
}
(A bare list is accepted as "scenes".) Every scene also gets the real frame of 1_cat_tho.mp4 at its
midpoint ("KHUNG GỐC") so the mock can be compared with the footage.
Output: storyboard/index.html (serve with `xmai.py duyet`), storyboard/storyboard_XX.jpg.
"""
import html
import json
import os
import statistics
import subprocess
import textwrap

from PIL import Image, ImageDraw, ImageFont

from common import proj_paths

TYPES = {"aroll": ("Người nói", "#c98a5a"), "aroll+overlay": ("Người nói + chữ/đồ hoạ", "#f0b47a"),
         "broll": ("B-roll", "#a78bfa"), "graphic": ("Motion graphic", "#3b82f6"),
         "screen": ("Màn hình", "#6b7a99"), "other": ("Khác", "#34d399")}
FIELDS = [("loi", "Lời"), ("hinh", "Hình"), ("chu", "Chữ"), ("chuyen_dong", "Chuyển động"),
          ("chuyen_canh", "Chuyển cảnh"), ("am_thanh", "Âm thanh")]


# ---------------------------------------------------------------- helpers
def grab(video, t, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1",
                    "-vf", "scale=-2:720", out], check=True)
    return out


def _lum(hx):
    hx = hx.lstrip("#")
    r, g, b = (int(hx[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _sat(hx):
    hx = hx.lstrip("#")
    c = [int(hx[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return max(c) - min(c)


def theme_of(style):
    """Plain black page (user's choice); only the accent comes from the style (most saturated colour)."""
    cols = [c["hex"] for c in style.get("colors", []) if c.get("hex", "").startswith("#") and len(c["hex"]) == 7]
    accent = (style.get("theme") or {}).get("accent") or (max(cols, key=_sat) if cols else "#4f8ef7")
    return {"bg": "#0a0a0a", "fg": "#F3F3F3", "accent": accent}


def fmt(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def esc(s):
    return html.escape(str(s or ""))


def rel(path, base):
    return os.path.relpath(os.path.abspath(path), base).replace("\\", "/")


# ---------------------------------------------------------------- page
CSS = """
:root{--bg:%(bg)s;--fg:%(fg)s;--accent:%(accent)s;--panel:color-mix(in srgb,var(--fg) 6%%,transparent);
--edge:color-mix(in srgb,var(--fg) 22%%,transparent);--muted:color-mix(in srgb,var(--fg) 62%%,transparent);
--guide:color-mix(in srgb,var(--fg) 24%%,transparent);--ok:#34d399;--todo:#fbbf24;
--display:%(display)s;--text:"Inter",system-ui,"Segoe UI",sans-serif;--mono:"JetBrains Mono",Consolas,monospace}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 var(--text)}
.wrap{max-width:1180px;margin:0 auto;padding:36px 16px 80px}
h1,h2,h3{font-family:var(--display);letter-spacing:-.02em;margin:0;text-wrap:balance}
h1{font-size:clamp(30px,6vw,56px);line-height:1.04}h2{font-size:clamp(21px,3vw,28px)}h3{font-size:19px}
.tc{font:12px var(--mono);color:var(--muted);letter-spacing:.04em}
.lede{color:var(--muted);max-width:72ch;margin:12px 0 0}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.chip{font:12px var(--mono);padding:4px 10px;border-radius:999px;border:1px solid var(--edge);background:var(--panel)}
.chip.ok{border-color:rgba(52,211,153,.5);color:var(--ok)}.chip.todo{border-color:rgba(251,191,36,.5);color:var(--todo)}
section{margin-top:52px}
.framed{position:relative;border-top:1.5px dashed var(--guide);border-bottom:1.5px dashed var(--guide);padding-block:22px}
.framed::before,.framed::after{content:"+";position:absolute;left:-6px;font:600 18px/1 var(--mono)}
.framed::before{top:-10px}.framed::after{bottom:-10px}
.dna{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:18px;margin-top:18px}
.box{background:var(--panel);border:1px solid var(--edge);border-radius:18px;padding:18px;min-width:0}
.sw{display:grid;grid-template-columns:repeat(auto-fill,minmax(80px,1fr));gap:8px;margin-top:12px}
.sw div{aspect-ratio:1.3;border-radius:10px;border:1px solid var(--edge);display:flex;align-items:flex-end;padding:6px;
font:10.5px/1.2 var(--mono)}
.font{margin-top:12px;font-size:26px;line-height:1.2}.font small{display:block;font:11px var(--mono);color:var(--muted)}
.track{display:flex;height:20px;border-radius:6px;overflow:hidden;margin-top:12px}.track span{display:block;height:100%%}
.legend{display:flex;flex-wrap:wrap;gap:6px 14px;margin-top:10px;font-size:12px;color:var(--muted)}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;vertical-align:-1px}
.timeline{display:flex;height:34px;border-radius:8px;overflow:hidden;margin-top:14px;border:1px solid var(--edge)}
.timeline a{display:block;height:100%%;border-right:1px solid var(--bg);color:#000;font:600 10px/34px var(--mono);
text-align:center;text-decoration:none;overflow:hidden}
table{width:100%%;border-collapse:collapse;font-size:13.5px}td{padding:5px 6px;border-bottom:1px solid var(--edge)}
td.n{font-family:var(--mono);text-align:right}
.beats{display:flex;flex-direction:column;gap:0;margin-top:22px}
.beats .beat{border-bottom:0;padding-block:26px}.beats .beat::after{display:none}
.beats .beat:last-child{border-bottom:1.5px dashed var(--guide)}.beats .beat:last-child::after{display:block}
.beat{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:22px;align-items:start}
.shots{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,%(figmax)s));gap:10px}
%(wide)s
figure{margin:0;position:relative;border-radius:12px;overflow:hidden;border:1px solid var(--edge);background:#000}
figure img,figure video{display:block;width:100%%;height:auto;aspect-ratio:%(ar)s;object-fit:contain;background:#000}
figcaption{position:absolute;left:8px;top:8px;font:600 10.5px/1 var(--mono);padding:4px 7px;border-radius:6px;
background:rgba(0,0,0,.72);color:#fff;letter-spacing:.04em}
figcaption.ours{background:var(--accent);color:#000}
.pending{aspect-ratio:%(ar)s;display:flex;align-items:center;justify-content:center;color:#aaa;font:12px var(--mono)}
.beat h3 .num{font-family:var(--mono);color:var(--accent);margin-right:8px}
.type{display:inline-block;font:600 11px var(--mono);padding:2px 8px;border-radius:6px;color:#000;margin-left:6px}
dl{display:grid;grid-template-columns:104px 1fr;gap:6px 12px;margin:12px 0 0;font-size:14px}
dt{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.06em;padding-top:2px}dd{margin:0;min-width:0}
textarea{width:100%%;min-height:54px;margin-top:12px;background:var(--panel);color:var(--fg);border:1px solid var(--edge);
border-radius:10px;padding:8px 10px;font:14px var(--text);resize:vertical}
.q{display:grid;gap:12px;margin-top:16px;padding:0;counter-reset:q}
.q li{list-style:none;background:var(--panel);border:1px solid var(--edge);border-radius:14px;padding:14px 16px 14px 52px;position:relative}
.q li::before{counter-increment:q;content:counter(q);position:absolute;left:16px;top:13px;width:24px;height:24px;border-radius:7px;
background:var(--accent);color:#000;font:600 13px/24px var(--mono);text-align:center}
.bar{position:sticky;bottom:0;margin-top:40px;padding:12px 0;background:linear-gradient(transparent,var(--bg) 30%%);display:flex;gap:12px;align-items:center}
button{background:var(--accent);color:#000;border:0;border-radius:10px;padding:11px 18px;font:600 14px var(--text);cursor:pointer}
#msg{color:var(--muted);font-size:13px}
@media(max-width:760px){.beat{grid-template-columns:1fr}dl{grid-template-columns:1fr}dt{padding-top:6px}}
"""

JS = """
const fb=document.querySelectorAll('textarea[data-scene]');
document.getElementById('save').onclick=async()=>{
 const body={chung:document.getElementById('chung').value,canh:{}};
 fb.forEach(t=>{if(t.value.trim())body.canh[t.dataset.scene]=t.value.trim()});
 const m=document.getElementById('msg');
 try{const r=await fetch('/gop-y',{method:'POST',body:JSON.stringify(body)});if(!r.ok)throw 0;
  m.textContent='Đã lưu góp ý. Nhắn "xong storyboard" cho Claude.'}
 catch(e){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(body,null,1)],{type:'application/json'}));
  a.download='gop_y.json';a.click();m.textContent='Đã tải gop_y.json — gửi file này cho Claude.'}};
// draft clips still rendering: poll until the file exists, then swap the placeholder for the video
document.querySelectorAll('[data-pending]').forEach(el=>{const src=el.dataset.pending;
 const t=setInterval(async()=>{try{const r=await fetch(src,{method:'HEAD'});if(r.ok){clearInterval(t);
  el.outerHTML=`<figure><video src="${src}" autoplay loop muted playsinline></video><figcaption class="ours">CLIP NHÁP</figcaption></figure>`}}catch(e){}},5000)});
"""


def build_page(data, scenes, sb, P, cut_dur, W, H):
    style = data.get("style", {})
    th = theme_of(style)
    fonts = style.get("fonts", [])
    display = (f'"{fonts[0]["family"]}",' if fonts else "") + '"Inter",system-ui,sans-serif'
    gf = "&".join(f"family={f['family'].replace(' ', '+')}:wght@{f.get('weight', 700)}" for f in fonts)
    links = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
             f'<link rel="stylesheet" href="https://fonts.googleapis.com/css2?{gf + "&" if gf else ""}'
             'family=Inter:wght@400;600&family=JetBrains+Mono:wght@400;600&display=swap">')
    css = CSS % {**th, "display": display, "ar": f"{W}/{H}", "figmax": "230px" if H > W else "1fr",
                 "wide": "" if H > W else ".shots figure:first-child{grid-column:1/-1}"}

    durs = [s.get("dur", 0) for s in scenes]
    by_type = {}
    for s in scenes:
        by_type[s.get("type", "other")] = by_type.get(s.get("type", "other"), 0) + s.get("dur", 0)
    total = sum(durs) or 1
    track = "".join(f'<span style="width:{100 * v / total:.1f}%;background:{TYPES.get(k, TYPES["other"])[1]}"></span>'
                    for k, v in by_type.items())
    legend = "".join(f'<span><i style="background:{TYPES.get(k, TYPES["other"])[1]}"></i>{TYPES.get(k, TYPES["other"])[0]} '
                     f'{100 * v / total:.0f}%</span>' for k, v in by_type.items())
    tl = "".join(f'<a href="#c{i + 1}" title="{esc(s.get("title"))}" style="width:{100 * s.get("dur", 0) / total:.2f}%;'
                 f'background:{TYPES.get(s.get("type", "other"), TYPES["other"])[1]}">{i + 1:02d}</a>'
                 for i, s in enumerate(scenes))
    swatches = "".join(f'<div style="background:{esc(c["hex"])};color:{"#000" if _lum(c["hex"]) > .5 else "#fff"}">'
                       f'{esc(c["hex"])} {esc(c.get("name", ""))}</div>' for c in style.get("colors", []))
    font_rows = "".join(f'<div class="font" style="font-family:\'{esc(f["family"])}\';font-weight:{f.get("weight", 700)}">'
                        f'Chữ mẫu Tiếng Việt 123<small>{esc(f["family"])} {f.get("weight", "")} · {esc(f.get("role", ""))}</small></div>'
                        for f in fonts)
    cuts_pm = len(scenes) / (cut_dur / 60) if cut_dur else 0
    n_todo = sum(1 for s in scenes if s.get("status") == "todo")

    beats = []
    for i, s in enumerate(scenes):
        figs = []
        for k, im in enumerate(s.get("img") or []):
            src = im["src"] if isinstance(im, dict) else im
            lab = im.get("label", "BẢN NHÁP") if isinstance(im, dict) else "BẢN NHÁP"
            figs.append(f'<figure><img loading="lazy" src="{esc(rel(src, sb))}" alt="{esc(s.get("title"))}">'
                        f'<figcaption class="ours">{esc(lab)}</figcaption></figure>')
        if s.get("clip"):
            src = esc(rel(s["clip"], sb))
            if s.get("clip_pending") and not os.path.exists(s["clip"]):
                figs.append(f'<figure data-pending="{src}"><div class="pending">clip nháp đang render…</div></figure>')
            else:
                figs.append(f'<figure><video src="{src}" autoplay loop muted playsinline></video>'
                            f'<figcaption class="ours">CLIP NHÁP</figcaption></figure>')
        figs.append(f'<figure><img loading="lazy" src="{esc(rel(s["_frame"], sb))}" alt="khung gốc">'
                    f'<figcaption>KHUNG GỐC {fmt(s.get("goc_at", s["at"]))}</figcaption></figure>')
        name, col = TYPES.get(s.get("type", "other"), TYPES["other"])
        dl = "".join(f"<dt>{lab}</dt><dd>{esc(s.get(k))}</dd>" for k, lab in FIELDS if s.get(k))
        st = s.get("status")
        if st:
            dl += (f'<dt>Trạng thái</dt><dd><span class="chip {"ok" if st == "ok" else "todo"}">'
                   f'{esc(s.get("status_note") or ("đã có bản nháp" if st == "ok" else "chưa có bản nháp"))}</span></dd>')
        beats.append(f'''<article class="beat framed" id="c{i + 1}"><div class="shots">{"".join(figs)}</div>
<div><div class="tc">{fmt(s["at"])}–{fmt(s["at"] + s.get("dur", 0))} · {s.get("dur", 0):.1f}s</div>
<h3><span class="num">{i + 1:02d}</span>{esc(s.get("title"))}<span class="type" style="background:{col}">{name}</span></h3>
<dl>{dl}</dl><textarea data-scene="{i + 1}" placeholder="Góp ý cảnh {i + 1:02d} (để trống nếu ưng)"></textarea></div></article>''')

    au = data.get("audio") or {}
    audio = "".join(f'<div class="box"><h3>{lab}</h3><p class="lede" style="margin-top:6px">{esc(au[k])}</p></div>'
                    for k, lab in (("giong", "Giọng"), ("nhac", "Nhạc nền"), ("sfx", "SFX")) if au.get(k))
    qs = "".join(f"<li>{esc(q)}</li>" for q in data.get("cau_hoi", []))
    return f'''<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Storyboard {esc(data.get("title", ""))}</title>
{links}<style>{css}</style></head><body><div class="wrap">
<header><div class="tc">STORYBOARD · XEM TRƯỚC KHI RENDER</div>
<h1 style="margin-top:10px">{esc(data.get("title", "Video"))}</h1>
<p class="lede">Từng cảnh theo đúng thứ tự trong video. Mỗi cảnh có bản nháp theo phong cách
{esc(style.get("name", ""))} đặt cạnh khung hình gốc, kèm lời, chữ, chuyển động, chuyển cảnh và âm thanh.
Góp ý ngay dưới từng cảnh rồi bấm "Lưu góp ý" ở cuối trang.</p>
<div class="chips"><span class="chip">{len(scenes)} cảnh · {fmt(cut_dur)}</span><span class="chip">{W}×{H}</span>
<span class="chip">{cuts_pm:.1f} cảnh/phút · trung vị {statistics.median(durs) if durs else 0:.1f}s</span>
<span class="chip">SFX: {esc(data.get("sfx_mode", "SFX gốc của agent"))}</span>
{f'<span class="chip todo">{n_todo} cảnh chưa có bản nháp</span>' if n_todo else '<span class="chip ok">mọi cảnh đã có bản nháp</span>'}</div>
</header>
<section class="framed"><h2>ADN của video này</h2><div class="dna">
<div class="box"><h3>Màu &amp; font</h3><div class="sw">{swatches or '<div>chưa khai màu</div>'}</div>{font_rows}</div>
<div class="box"><h3>Tỉ lệ thời lượng theo loại cảnh</h3><div class="track">{track}</div><div class="legend">{legend}</div>
<h3 style="margin-top:18px">Dòng thời gian</h3><div class="timeline">{tl}</div></div>
<div class="box"><h3>Nhịp</h3><table>
<tr><td>Số cảnh</td><td class="n">{len(scenes)}</td></tr>
<tr><td>Cảnh / phút</td><td class="n">{cuts_pm:.1f}</td></tr>
<tr><td>Cảnh ngắn nhất</td><td class="n">{min(durs) if durs else 0:.1f}s</td></tr>
<tr><td>Cảnh dài nhất</td><td class="n">{max(durs) if durs else 0:.1f}s</td></tr></table></div>
</div></section>
<section><h2>Từng cảnh</h2><div class="beats">{"".join(beats)}</div></section>
{f'<section class="framed"><h2>Âm thanh</h2><div class="dna">{audio}</div></section>' if audio else ""}
<section><h2>Cần bạn chốt trước khi render</h2><ol class="q">{qs or "<li>Cảnh nào chưa ưng thì ghi vào ô góp ý của cảnh đó.</li>"}</ol>
<textarea id="chung" placeholder="Góp ý chung cho cả video"></textarea></section>
<div class="bar"><button id="save">Lưu góp ý</button><span id="msg"></span></div>
</div><script>{JS}</script></body></html>'''


# ---------------------------------------------------------------- sheets (chat / phone)
def _font(size, bold=False):
    for p in (("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
              "/System/Library/Fonts/Supplemental/Arial.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


def sheets(scenes, sb, cols_n=3, rows_n=2, tw=360):
    f_t, f_b = _font(22, True), _font(16)
    th = tw * 16 // 9
    cell_h = th + 140
    out = []
    per = cols_n * rows_n
    for p in range(0, len(scenes), per):
        page = scenes[p:p + per]
        cols, rows = min(cols_n, len(page)), -(-len(page) // cols_n)
        im = Image.new("RGB", (cols * (tw + 24) + 24, rows * (cell_h + 24) + 24), "#151515")
        d = ImageDraw.Draw(im)
        for k, s in enumerate(page):
            x, y = 24 + (k % cols_n) * (tw + 24), 24 + (k // cols_n) * (cell_h + 24)
            src = s.get("img") or []
            src = (src[0]["src"] if isinstance(src[0], dict) else src[0]) if src else s["_frame"]
            t = Image.open(src).convert("RGB")
            t.thumbnail((tw, th))
            im.paste(t, (x + (tw - t.width) // 2, y))
            ty = y + th + 8
            d.text((x, ty), f"{p + k + 1:02d} · {fmt(s['at'])} · {s.get('title', '')}", font=f_t, fill="#FFB347")
            ty += 30
            note = " · ".join(str(s.get(k2)) for k2 in ("chu", "am_thanh") if s.get(k2))
            for line in (textwrap.wrap("Lời: " + str(s.get("loi", "")), 40)[:2] + textwrap.wrap(note, 40)[:3]):
                d.text((x, ty), line, font=f_b, fill="#DDDDDD")
                ty += 20
        path = os.path.join(sb, f"storyboard_{p // per + 1:02d}.jpg")
        im.save(path, quality=88)
        out.append(path)
    return out


def make(proj, scenes_path):
    P = proj_paths(proj)
    data = json.load(open(scenes_path, encoding="utf-8"))
    if isinstance(data, list):
        data = {"scenes": data}
    scenes = data["scenes"]
    sb = os.path.join(P["root"], "storyboard")
    fr = os.path.join(P["work"], "sb_frames")
    os.makedirs(fr, exist_ok=True)
    os.makedirs(sb, exist_ok=True)
    cut = json.load(open(P["cut"], encoding="utf-8"))
    for i, s in enumerate(scenes):
        absp = lambda x: x if os.path.isabs(x) else os.path.join(P["root"], x)
        s["img"] = [{**x, "src": absp(x["src"])} if isinstance(x, dict) else absp(x) for x in (s.get("img") or [])]
        if s.get("clip") and not os.path.isabs(s["clip"]):
            s["clip"] = os.path.join(P["root"], s["clip"])
        t = s.get("goc_at", s["at"]) + min(s.get("dur", 0) / 2, max(0.0, cut["duration"] - s.get("goc_at", s["at"]) - 0.1))
        s["_frame"] = grab(P["cut_mp4"], t, os.path.join(fr, f"{i + 1:02d}.jpg"))
    cv = data.get("canvas") or {}
    total = sum(s.get("dur", 0) for s in scenes) or cut["duration"]
    page = build_page(data, scenes, sb, P, total, cv.get("w", cut["w"]), cv.get("h", cut["h"]))
    with open(os.path.join(sb, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    for old in os.listdir(sb):
        if old.startswith("storyboard_") and old.endswith(".jpg"):
            os.remove(os.path.join(sb, old))
    out = sheets(scenes, sb)
    print("Storyboard:", os.path.join(sb, "index.html"))
    print("Ảnh gửi chat:", *out, sep="\n  ")
    return out

