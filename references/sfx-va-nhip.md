# SFX và nhịp — luật mặc định

## 1. Hai chế độ SFX (hỏi người dùng ở Bước 3)

| Chế độ | Khi nào | Làm gì |
|---|---|---|
| **A. SFX mặc định** | Người dùng chọn mặc định, hoặc mẫu style không có thông tin âm thanh | Áp đúng luật ở mục 2 |
| **B. Theo mẫu style** | Người dùng chọn theo mẫu, và `style/style.md` có mục âm thanh đo từ video mẫu hoặc người dùng mô tả | Dùng loại tiếng, mật độ, âm lượng, chỗ đặt ghi trong đó. Mục nào không ghi thì quay về mục 2 |

Cả hai chế độ đều giữ 3 điều:
- Mỗi tiếng trỏ về một sự kiện trên hình. Điểm cắt thường (jump cut dọn lời) im lặng (L23).
- Giọng nói luôn là to nhất. SFX nhỏ hơn giọng ít nhất 6 dB.
- Dựng xong, liệt kê mọi SFX: mốc thời gian, tên file, mã luật (L…) hoặc mã sự kiện trong `style/style.md`.

Mẫu style không có âm thanh (chỉ có chữ, ảnh, whiteboard không nhắc tiếng) thì chỉ có chế độ A. Nói rõ điều đó.

## 2. Luật SFX mặc định (chế độ A)

Đọc `references/sound-effects-guide.md` (bảng luật L1–L23, Phần 2) trước khi chèn bất kỳ tiếng nào. Dự án có tài liệu SFX riêng (do CLAUDE.md chỉ định, ví dụ cho video short) thì theo tài liệu đó.

- **Nguồn file SFX:** myinstants trước, ElevenLabs sau (cần tài khoản của người dùng). Không lấy được file thì báo,
  không chèn tiếng thay thế tuỳ tiện. Các kho trong cột "Nghe thử" của guide chỉ để nghe tham khảo.
- Không cắt tiếng ra từ video mẫu để dùng lại.

## 3. Ba quy tắc nhịp đặt tiếng (sound-effects-guide §0.2)

| Vị trí | Dùng cho | Cách đặt |
|---|---|---|
| **TRƯỚC** điểm hình (dọn đường) | Riser, reverse whoosh | Bắt đầu sớm 0,5–2 s, **dừng chết đúng** khoảnh khắc chính |
| **TRÙNG** điểm hình | Impact, pop, ding, click | Đỉnh tiếng rơi đúng frame sự kiện. Lệch 50 ms đã thấy cẩu thả |
| **VẮT QUA** điểm cắt | Whoosh chuyển cảnh có chuyển động | Bắt đầu ngay trước điểm cắt, đỉnh khi khung đổi, đuôi kéo sang sau |

- Đỉnh tiếng không đè lên âm tiết quan trọng của lời nói, nếu cần thì xê dịch vài chục ms.
- **Im lặng cũng là một SFX:** riser rồi cắt vào im lặng, hoặc im 0,3–1 s ngay sau hook hay trước câu chốt (tối đa 2 lần/video, L15).

## 4. Nhịp hình và chữ

- **"Hình chậm, chữ nhanh":** chữ / caption đổi khoảng 0,4–0,5 s một lần, hình (b-roll, cảnh đồ hoạ) giữ lâu hơn nhiều.
  Lỗi phổ biến nhất là cắt hình theo nhịp phụ đề.
- **Zoom punch đặt tay, không đánh ở mọi điểm chuyển:** khoảng 1 nhịp mỗi 17 s, hai nhịp cách nhau ≥ 6 s, đoạn mở đầu
  chỉ 1–2 nhịp. Dày hơn nhìn giật liên tục.
- **Cảnh đồ hoạ:** 4–7 s/cảnh (dọc) hoặc 6–9 s/cảnh (ngang). Cảnh > 11 s thì đổi hình. Hai cảnh liền nhau không cùng dạng.
- **Mật độ SFX:** ding chỉ đánh vào nhịp chính của mỗi màn, không đánh từng dòng trong list (≤ 0,20 volume).
  Video ~100 s khoảng 68 điểm là vừa, 119 điểm là quá dày. Video ngắn bán hàng 30–60 s khoảng 5–10 điểm.

Nhịp đo được từ video mẫu (ghi trong `style/style.md`) thắng mục 4. Mục 3 luôn giữ.
