"""XMAI edit single video — workflow CLI.

  cat VIDEO [SCRIPT] --ten NAME [--root DIR]   transcribe + auto rough cut -> 1_cat_tho.mp4, review.html, work/plan.md
  lam-lai PROJ                                 re-apply decisions + work/edits.json, re-render the cut
  sua PROJ [--drop 3,7-9] [--keep 12-15] [--fix "120=chữ"]   manual overrides (word ids from plan.md), then lam-lai
  soat PROJ                                    re-listen to the cut phrase by phrase -> work/soat_cat.md
  duyet PROJ [--port 8770]                     serve review.html + storyboard/ (saves edits.json, gop_y.json)
  capcut-cat PROJ --name NAME                  CapCut draft "<NAME> · bản cắt" (cut clips + rough captions)
  tu-capcut PROJ NAME                          read that draft back (user re-cut it) -> new cut
  storyboard PROJ SCENES.json                  storyboard/index.html + storyboard_XX.jpg
  capcut PROJ --edit EDIT.json --name NAME     final CapCut draft from the project's edit.json
  capcut PROJ --video FINAL.mp4 --name NAME    fallback: finished video + editable captions [--no-subs]
  xuat PROJ FILE --noi-dung "..." [--v 2]      copy finished video to out/ with the naming rule
  duyet-final PROJ VIDEO [--port 8773]         check page for a finished video (pause -> timestamp -> notes)
Run with: python -I -X utf8 <skill>/scripts/xmai.py ...
"""
import argparse
import datetime
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import clean_script, load_json, probe, proj_paths, run, save_json  # noqa: E402
import cut as C  # noqa: E402


def today():
    return datetime.date.today().strftime("%y.%m.%d")


def ids(spec):
    out = []
    for part in filter(None, (spec or "").split(",")):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


def vocab_hint(sentences):
    """Short whisper prompt: disfluencies (keeps retakes visible) + names / English terms from the script.
    Never the whole script — a long prompt makes whisper hallucinate on pauses."""
    import re
    terms = []
    for s in sentences or []:
        for k, raw in enumerate(s.split()):
            t = raw.strip(".,!?;:()\"'")
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.\-]*", t) or t in terms:
                continue
            name = k > 0 and t[0].isupper()                 # capitalised mid-sentence = proper noun
            foreign = re.search(r"[fjwzFJWZ0-9]", t)        # letters Vietnamese does not use
            if name or foreign:
                terms.append(t)
    return "Ừm, à, ok rồi, nói lại. " + " ".join(terms[:25])


# ---------------------------------------------------------------- cut pipeline
def build(proj, render_cut=True):
    P = proj_paths(proj)
    meta = load_json(P["meta"])
    words = load_json(P["words"])
    edits = load_json(P["edits"], {}) or {}
    sentences = meta.get("sentences")
    st = C.decide(words, sentences, edits)
    energy = C.Energy(P["wav"])
    if edits.get("intervals"):                       # came back from CapCut: trust the user's cut
        ivs = edits["intervals"]
        for w in words:
            mid = (w["s"] + w["e"]) / 2
            inside = any(a <= mid <= b for a, b in ivs)
            st[w["i"]].update(keep=inside, why="" if inside else "cắt trong CapCut")
    else:
        ivs = C.intervals(words, st, energy, meta["dur"], pause=meta["pause"], sent_pause=meta["sent_pause"])
    kept, total = C.remap(words, st, ivs, edits.get("fix"))
    save_json(P["cut"], {"source": meta["source"], "fps": meta["fps"], "w": meta["w"], "h": meta["h"],
                         "intervals": ivs, "duration": round(total, 3), "words": kept,
                         "sentences": sentences})
    write_plan(P, words, st, ivs, total, sentences)
    import review
    review.write_page(P, words, st, edits, sentences)
    if render_cut:
        d = C.render(meta["source"], ivs, P["cut_mp4"], os.path.join(P["work"], "filter_cut.txt"))
        print(f"1_cat_tho.mp4: {d:.1f}s (gốc {meta['dur']:.1f}s, {len(ivs)} đoạn giữ)")
    return st, ivs


def write_plan(P, words, st, ivs, total, sentences):
    L = [f"# Bản cắt — giữ {len(ivs)} đoạn, {total:.1f}s\n",
         "Mã số trong [ ] là id từ — dùng cho `xmai.py sua --drop/--keep/--fix`.\n"]
    cur = None
    for w in words:
        s = st[w["i"]]
        if s["chunk"] != cur:
            cur = s["chunk"]
            L.append(f"\n**{w['s']:.2f}s** ")
        mark = f"~~{w['w']}~~[{w['i']}]" if not s["keep"] else f"{w['w']}[{w['i']}]"
        L.append(mark + " ")
    L.append("\n\n## Đã bỏ\n")
    for w in words:
        if not st[w["i"]]["keep"]:
            L.append(f"- [{w['i']}] {w['s']:.2f}s `{w['w']}` — {st[w['i']]['why']}\n")
    flags = [w for w in words if st[w["i"]]["flag"] and st[w["i"]]["keep"]]
    if flags:
        L.append("\n## Cần nghe lại\n")
        L += [f"- [{w['i']}] {w['s']:.2f}s `{w['w']}` — {st[w['i']]['flag']}\n" for w in flags]
    if sentences:
        got = {s["sent"] for s in st.values() if s["keep"] and s["sent"] is not None}
        miss = [f"- câu {i + 1}: {t}\n" for i, t in enumerate(sentences) if i not in got]
        if miss:
            L.append("\n## Câu kịch bản KHÔNG tìm thấy trong bản quay\n")
            L += miss
    with open(P["plan"], "w", encoding="utf-8") as f:
        f.write("".join(L))


def cmd_cat(a):
    src = os.path.abspath(a.video)
    root = os.path.abspath(a.root or os.getcwd())
    proj = os.path.join(root, f"{today()} - {a.ten}")
    P = proj_paths(proj)
    os.makedirs(P["work"], exist_ok=True)
    os.makedirs(P["out"], exist_ok=True)
    info = probe(src)
    sentences = None
    if a.script:
        sentences = clean_script(open(a.script, encoding="utf-8").read())
        shutil.copy(a.script, os.path.join(P["work"], "kich_ban.txt"))
    save_json(P["meta"], {"source": src, "dur": info["dur"], "fps": info["fps"], "w": info["w"], "h": info["h"],
                          "sentences": sentences, "pause": a.pause, "sent_pause": a.sent_pause})
    if not os.path.exists(P["words"]):
        import transcribe
        hint = vocab_hint(sentences)
        transcribe.transcribe(src, P["wav"], P["words"], a.model, hint)
    if not os.path.exists(P["proxy"]):              # browser-safe preview for the review page
        run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", "scale=-2:720,format=yuv420p", "-c:v", "libx264",
             "-preset", "veryfast", "-crf", "28", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", P["proxy"]])
    build(proj)
    print("Dự án:", proj)


def cmd_lam_lai(a):
    build(a.proj)


def cmd_sua(a):
    P = proj_paths(a.proj)
    e = load_json(P["edits"], {}) or {}
    drop, keep = set(e.get("drop", [])), set(e.get("keep", []))
    for i in ids(a.drop):
        drop.add(i); keep.discard(i)
    for i in ids(a.keep):
        keep.add(i); drop.discard(i)
    fix = e.get("fix", {})
    for f in a.fix or []:
        k, _, v = f.partition("=")
        fix[k.strip()] = v.strip()
    e.update(drop=sorted(drop), keep=sorted(keep), fix=fix)
    save_json(P["edits"], e)
    build(a.proj)


def cmd_soat(a):
    import soat
    sys.exit(1 if soat.soat(a.proj) else 0)


def cmd_duyet(a):
    import review
    review.serve(a.proj, a.port)


def cmd_duyet_final(a):
    import final_check
    meta = load_json(proj_paths(a.proj)["meta"], {}) or {}
    final_check.serve(a.proj, a.video, vocab_hint(meta.get("sentences")), a.port)


def cmd_capcut_cat(a):
    import capcut_io
    capcut_io.export_cut(a.proj, a.name)


def cmd_tu_capcut(a):
    import capcut_io
    ivs = capcut_io.read_cut(a.proj, a.name)
    P = proj_paths(a.proj)
    e = load_json(P["edits"], {}) or {}
    e["intervals"] = ivs
    save_json(P["edits"], e)
    build(a.proj)


def cmd_storyboard(a):
    import storyboard
    storyboard.make(a.proj, a.scenes)


def cmd_capcut(a):
    import capcut_io
    if a.edit:
        import capcut_export
        import json
        if capcut_io.capcut_running():
            sys.exit("CapCut đang mở — nhờ người dùng thoát hẳn CapCut rồi chạy lại.")
        edit = json.load(open(a.edit, encoding="utf-8"))
        print("Bản nháp CapCut:", capcut_export.write_draft(edit, a.name, capcut_export.DEFAULT_DRAFTS))
    elif a.video:
        capcut_io.export_final(a.proj, a.video, a.name, not a.no_subs)
    else:
        sys.exit("Cần --edit EDIT.json (do bước dựng viết ra) hoặc --video THANH_PHAM.mp4")


def cmd_xuat(a):
    P = proj_paths(a.proj)
    v = f" (v{a.v})" if a.v and a.v > 1 else ""
    dst = os.path.join(P["out"], f"{today()} - {a.noi_dung}{v}.mp4")
    if os.path.exists(dst):
        sys.exit(f"Đã có {dst} — dùng --v để ra bản mới, không ghi đè.")
    shutil.copy(a.file, dst)
    print("Thành phẩm:", dst)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("cat"); p.add_argument("video"); p.add_argument("script", nargs="?")
    p.add_argument("--ten", required=True); p.add_argument("--root"); p.add_argument("--model", default="medium")
    p.add_argument("--pause", type=float, default=0.22); p.add_argument("--sent-pause", type=float, default=0.32)
    p.set_defaults(f=cmd_cat)
    p = sp.add_parser("lam-lai"); p.add_argument("proj"); p.set_defaults(f=cmd_lam_lai)
    p = sp.add_parser("sua"); p.add_argument("proj"); p.add_argument("--drop"); p.add_argument("--keep")
    p.add_argument("--fix", action="append"); p.set_defaults(f=cmd_sua)
    p = sp.add_parser("soat"); p.add_argument("proj"); p.set_defaults(f=cmd_soat)
    p = sp.add_parser("duyet"); p.add_argument("proj"); p.add_argument("--port", type=int, default=8770)
    p.set_defaults(f=cmd_duyet)
    p = sp.add_parser("duyet-final"); p.add_argument("proj"); p.add_argument("video")
    p.add_argument("--port", type=int, default=8773); p.set_defaults(f=cmd_duyet_final)
    p = sp.add_parser("capcut-cat"); p.add_argument("proj"); p.add_argument("--name", required=True)
    p.set_defaults(f=cmd_capcut_cat)
    p = sp.add_parser("tu-capcut"); p.add_argument("proj"); p.add_argument("name"); p.set_defaults(f=cmd_tu_capcut)
    p = sp.add_parser("storyboard"); p.add_argument("proj"); p.add_argument("scenes"); p.set_defaults(f=cmd_storyboard)
    p = sp.add_parser("capcut"); p.add_argument("proj"); p.add_argument("--edit"); p.add_argument("--video")
    p.add_argument("--no-subs", action="store_true"); p.add_argument("--name", required=True)
    p.set_defaults(f=cmd_capcut)
    p = sp.add_parser("xuat"); p.add_argument("proj"); p.add_argument("file"); p.add_argument("--noi-dung", required=True)
    p.add_argument("--v", type=int); p.set_defaults(f=cmd_xuat)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
