# XMAI · Edit single video (skill cho Claude Code)

Edit một video theo style của mẫu bạn gửi (video, link, mô tả, ảnh, whiteboard): cắt thô theo kịch bản → trang duyệt cắt →
phân tích mẫu và chốt style → storyboard (tuỳ chọn) → dựng → xuất draft CapCut và/hoặc file final → trang check bản final.

## Cài
```bash
git clone https://github.com/Annie-246/xmai-edit-single-video-skill.git ~/.claude/skills/xmai-edit-single-video
```
Windows (PowerShell): `git clone https://github.com/Annie-246/xmai-edit-single-video-skill.git "$env:USERPROFILE\.claude\skills\xmai-edit-single-video"`

Mở lại Claude Code rồi gõ `/xmai-edit-single-video`.

## Cần cài
Python 3.9+ (`pillow numpy faster-whisper`) · ffmpeg + ffprobe · `yt-dlp` nếu gửi link video mẫu ·
CapCut bản máy tính nếu muốn xuất draft (Windows).

## Ghi chú
- Xuất CapCut dựa trên mẫu draft lấy từ CapCut 9.x. Hiệu ứng và font hệ thống của CapCut phải có sẵn trong cache máy bạn;
  bản công khai này đã bỏ đường dẫn riêng và **chưa được thử trên máy khác**.
- Không kèm file SFX, nhạc hay video. Kiểm quyền dùng trước khi đăng.
- Font trong `assets/fonts/` theo SIL Open Font License (thông tin bản quyền nằm trong từng file).
