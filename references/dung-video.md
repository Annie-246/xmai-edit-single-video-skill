# Dựng video theo style đã chốt

## 1. Dữ liệu từ bước cắt (thư mục dự án `<gốc>/<yy.mm.dd> - <tên>/`)

| File | Nội dung |
|---|---|
| `1_cat_tho.mp4` | Bản cắt đã duyệt (nền để dựng) |
| `work/cut.json` | `source` (video gốc), `fps`, `w`, `h`, `intervals` ([[s,e]] giây trong video gốc), `duration`, `sentences` (kịch bản đã tách câu hoặc null), `words`: `[{"i", "w", "s", "e", "sent"}]` — **s/e là giây trên `1_cat_tho.mp4`**, `w` đã gồm chữ người dùng sửa, `sent` = số câu kịch bản |
| `work/kich_ban.txt` | Kịch bản gốc (nếu có) |
| `work/words.json` | Bóc băng gốc theo thời gian video gốc (chỉ dùng khi cần lấy lại đoạn bị cắt) |

Không bóc băng lại. Cắt thêm thì dùng `xmai.py sua` rồi `lam-lai`, không cắt riêng trong code dựng.

## 2. Code dựng nằm trong dự án
- Viết vào `PROJ/work/build/`. Đọc `style/style.md`, `1_cat_tho.mp4`, `work/cut.json`; ra 1 video hoàn chỉnh trong `work/`.
- Công cụ chọn theo style và theo thứ máy đang có (ffmpeg + Pillow, HTML chụp ảnh, Remotion, HyperFrames…). Cần cài
  thêm thì hỏi người dùng trước.
- Ghi vào cuối `style/style.md` mục **Cách dựng**: lệnh chạy lại và file nào điều khiển cảnh nào.

## 3. Ba thứ code dựng phải làm được
1. **Ảnh tĩnh của một cảnh** trông như thành phẩm, đặt trên khung hình thật (dùng cho chốt style và storyboard).
2. **Clip nháp 540p 2–4 s** cho cảnh có chuyển động.
3. **Video hoàn chỉnh.**

Ảnh tĩnh và video hoàn chỉnh dùng chung một đoạn code vẽ, để cái đã duyệt đúng là cái được render.

## 4. `edit.json` cho bản nháp CapCut (tuỳ chọn)
Viết ra khi người dùng muốn chữ và lớp sửa được trong CapCut.

```json
{"canvas": {"width": 1080, "height": 1920, "fps": 30},
 "tracks": [
  {"type": "video", "name": "Video", "clips": [
    {"src": "D:/du-an/1_cat_tho.mp4", "in": 0, "start": 0, "dur": 4.2,
     "transform": {"x": 540, "y": 960, "scale": 1}, "keyframes": {"scale": [[0, 1], [4.2, 1.08]]}}]},
  {"type": "text", "name": "Chữ", "clips": [
    {"text": "Xin chào", "start": 0.4, "dur": 1.2, "transform": {"x": 540, "y": 1380, "scale": 1},
     "style": {"family": "Inter", "weight": 900, "size": 10, "color": "#FFFFFF",
               "stroke": {"color": "#000000", "width": 0.08},
               "ranges": [{"start": 4, "end": 8, "color": "#FFD400"}]},
     "anim_in": {"preset": "pop", "dur": 0.25}}]},
  {"type": "audio", "name": "SFX", "clips": [
    {"src": "D:/du-an/work/sfx/pop.mp3", "start": 0.4, "dur": 0.4, "volume": 0.4}]}]}
```

- Thời gian: giây trên timeline. Toạ độ: tâm phần tử theo px. Thứ tự track = thứ tự lớp.
- `style` còn có `shadow`, `background`, `italic`, `align`, `max_width`, `letter_spacing`, `line_spacing`, `font`
  (đường dẫn TTF, dùng cho font ngoài `assets/fonts.json`).
- `anim_in` / `anim_out`: `fade|pop|bounce|zoom_in|zoom_out|slide_up|slide_down|slide_left|slide_right`.
- Keyframe: `x`, `y`, `scale`, `alpha`, `rotation`. Chuyển động chữ bằng keyframe, KHÔNG dùng id hiệu ứng CapCut
  (làm CapCut văng).
- Chi tiết đầy đủ: đọc `scripts/capcut_export.py`.
