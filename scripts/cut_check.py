"""Soát bản cắt (máy cắt hoặc cắt tay trong CapCut) — chạy sau `cat`, `lam-lai`, `tu-capcut`.

usage: python cut_check.py PROJ        (đọc PROJ/work/plan.md; exit 1 nếu có chỗ cần nghe lại)

Bắt 2 lỗi đã gặp ở Slotbound 26.11.23 (bản cắt tay CapCut):
1. MẨU CỤT: bỏ ≥3 chữ giữa một câu rồi giữ phần đuôi -> câu còn lại mất đầu
   ("~~Mình đã đọc trọn vẹn một buổi phỏng~~ vấn của anh ấy…"). Sửa: bỏ luôn phần đuôi, hoặc lấy lại phần đầu.
2. NÓI LẠI CẢ CÂU: hai câu liền nhau cùng được giữ mà mở đầu giống nhau / trùng phần lớn chữ -> theo luật
   "ý cuối cùng" chỉ giữ lần sau. Luật cắt của khung chỉ bắt kiểu nói lại từ chữ vừa nói, không bắt kiểu này.
"""
import os, re, sys

TOK = re.compile(r"(~~)?([^\s\[\]~]+)(?:~~)?\[(\d+)\]")


def blocks(plan):
    out = []
    for line in open(plan, encoding="utf-8"):
        m = re.match(r"\*\*([\d.]+)s\*\*\s(.*)", line)
        if not m:
            if line.startswith("## "):
                break
            continue
        ws = [(bool(a), w, int(i)) for a, w, i in TOK.findall(m.group(2))]
        out.append((float(m.group(1)), ws))
    return out


def norm(w):
    return re.sub(r"[^\w]", "", w.lower())


def check(proj):
    plan = os.path.join(proj, "work", "plan.md")
    bl = blocks(plan)
    issues = []
    for t, ws in bl:
        run = 0
        for k, (drop, w, i) in enumerate(ws):
            if drop:
                run += 1
            else:
                if run >= 3 and k - run > -1:
                    left = " ".join(x[1] for x in ws[max(0, k - run):k])
                    right = " ".join(x[1] for x in ws[k:k + 5])
                    issues.append((t, f"MẨU CỤT: bỏ \"{left}\" nhưng giữ \"{right}…\" [{i}]"))
                run = 0
    kept = [(t, [norm(w) for d, w, _ in ws if not d], ws) for t, ws in bl]
    kept = [k for k in kept if len(k[1]) >= 5]
    for (t1, a, w1), (t2, b, w2) in zip(kept, kept[1:]):
        same_start = a[:4] == b[:4]
        overlap = len(set(a) & set(b)) / max(1, min(len(set(a)), len(set(b))))
        if same_start or overlap >= 0.7:
            ids = [i for d, _, i in w1 if not d]
            issues.append((t1, f"NÓI LẠI CẢ CÂU: {t1:.1f}s và {t2:.1f}s cùng được giữ (\"{' '.join(a[:6])}…\") — giữ lần sau, bỏ [{ids[0]}-{ids[-1]}]"))
    return issues


if __name__ == "__main__":
    iss = check(sys.argv[1])
    for t, m in iss:
        print(f"{int(t // 60)}:{t % 60:04.1f}  {m}")
    print("OK" if not iss else f"{len(iss)} chỗ cần nghe lại / sửa bằng `xmai.py sua --drop/--keep`")
    sys.exit(1 if iss else 0)
