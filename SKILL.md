---
name: xmai-edit-single-video
description: Edit MỘT video theo style của mẫu người dùng gửi (1–3 video mẫu, link, bản mô tả, ảnh hoặc whiteboard về style) mà không đóng gói thành skill phong cách - cắt thô theo kịch bản, dừng cho duyệt cắt (trang duyệt hoặc CapCut), tự phân tích mẫu, chốt style bằng khung nháp, storyboard tuỳ chọn, dựng, xuất CapCut và/hoặc file final, trang check bản final. Dùng khi người dùng nói "XMAI edit single video", "edit video này giống video này", "edit theo style trong link này", "dựng giống mẫu này", "edit 1 video theo mô tả / whiteboard style", hoặc gửi video thô kèm một mẫu muốn edit giống.
---

# XMAI edit single video

Người dùng đưa video thô + mẫu style → edit thẳng video đó. Style và code dựng chỉ nằm trong thư mục dự án.
**Không tạo skill mới, không sửa file nào trong thư mục skill này.**

Lệnh: `python -I -X utf8 "<skill>/scripts/xmai.py" <lệnh> ...` (`<skill>` = thư mục chứa file này; `--help` xem đủ).
Cần Python 3.9+, ffmpeg, `faster-whisper`, `numpy`, `Pillow`; link video cần thêm `yt-dlp`. Thiếu gì thì báo và hỏi
trước khi cài. Đầu mỗi bước, nói một câu sắp làm gì.

## Luật chung (mọi bước)
- Dự án: `<thư mục làm việc>/<yy.mm.dd> - <tên>/` (cài đặt riêng của người dùng chỉ định ổ / thư mục khác thì theo đó).
  Không ghi đè video gốc, b-roll gốc, font gốc.
- Thành phẩm: `out/yy.mm.dd - <nội dung> (vN).mp4` (bản đầu không có `(vN)`) — lệnh `xuat` đặt tên và chặn ghi đè.
- SFX và nhịp: `references/sfx-va-nhip.md` (bắt buộc đọc trước khi chèn tiếng).
- Báo cáo bằng tiếng Việt, ngắn. Chưa kiểm tra được điều gì thì nói rõ.
- **Làm tiếp dự án cũ** (phiên mới, sửa bản final): đọc `style/style.md` và `work/` trước, không phân tích lại.

## Bước 1 — Nhận đầu vào, cắt thô
Cần: **video thô** + **mẫu style** (video, link, mô tả, ảnh, whiteboard — dạng nào cũng được); **kịch bản** nếu có.
Thiếu video thô hoặc chưa có mẫu / mô tả style nào thì hỏi, còn lại cứ làm.

1. Kịch bản dán trong chat → lưu `kich_ban.txt` vào scratchpad. Kịch bản bị cụt ("…") → hỏi phần còn lại.
   Không có kịch bản vẫn chạy được (chỉ bỏ khoảng lặng, từ đệm, lặp từ).
2. `xmai.py cat VIDEO kich_ban.txt --ten "<tên ngắn>" [--root THƯ_MỤC]` (bóc băng TỪNG CỤM giữa hai quãng ngừng; trên CPU
   mất vài lần thời lượng video, chạy nền. **Đợi lệnh báo xong hẳn** rồi mới chạy bước đọc file của dự án) → `1_cat_tho.mp4`, `review.html`, `work/plan.md`, `work/cut.json`.
   - **Nói lại thì giữ lần sau cùng:** ở mỗi chỗ ngắt (dừng ≥ 0,45 s hoặc "ok rồi"), nếu người nói quay lại nói
     từ một chữ đã nói ngay trước đó thì cắt từ chữ đó tới hết chỗ ngắt (kể cả 1–2 chữ bỏ lửng như "Và…").
     "ok rồi" / "nói lại" đứng riêng, lặp 2–4 từ liền nhau, từ đệm đứng riêng (ờ, à, ừm) cũng bị bỏ.
     Lặp 1 từ để nhấn ("rất rất") và chữ cá tính (luôn, nha, ạ) được giữ.
   - Kịch bản chỉ dùng để SOÁT: lời ngoài kịch bản được giữ nhưng đánh dấu nghe lại; câu kịch bản không thấy
     trong bản cắt được liệt kê.
   - Lặng giữa chữ còn 0,22 s, cuối câu 0,32 s (`--pause`, `--sent-pause`; chỉnh theo yêu cầu người dùng); điểm cắt
     bám chỗ êm nhất, không cắt vào chữ, vuốt âm 10 ms.
3. **ĐỌC KỸ `work/plan.md`** (mã [số] = id từ): mục "Cần nghe lại", "Câu kịch bản KHÔNG tìm thấy" (bóc băng nghe sai
   hoặc người nói bỏ câu), các từ gạch bị bỏ. Sửa máy sai bằng
   `xmai.py sua PROJ --drop 12,40-44 --keep 57-60 --fix "88=Topview"` (tự dựng lại).
4. **Cắt sạch ngay lần đầu.** Soát `plan.md` theo đủ các lỗi sau rồi sửa bằng `sua`:
   - Câu bỏ dở rồi đổi sang cách nói khác ("Nhưng để có thể…") → máy không bắt được, phải `--drop`.
   - Nói một ý nhiều lần → giữ lần CUỐI **đầy đủ**. Đọc cả mục "Đã bỏ": lần sau trọn vẹn bị bỏ nhầm
     còn lần trước vấp được giữ → đảo lại (`--keep` / `--drop`).
   - "ok", "ok rồi", "ok thì" ở đầu câu; chữ lẻ vô nghĩa giữa hai quãng ngừng.
   - Lặp "giả" qua ranh giới hai câu ("…một Pinterest MCP. Pinterest MCP này…") → giữ cả hai.
5. **BẮT BUỘC nghe lại bản đã cắt:** `xmai.py soat PROJ` (chạy nền) → đọc HẾT `work/soat_cat.md`, cả dòng
   không có ⚠. Còn lỗi thì `sua`, rồi `soat` lại cho tới khi sạch. Dòng ⚠ giữ có chủ ý thì nói rõ lý do.
   Cụm chữ bóc ra vô lý trên một đoạn có tiếng nói thật → đừng tự bỏ, đưa vào "cần nghe lại".
   Chưa qua bước này thì KHÔNG gửi bản cắt cho người dùng duyệt.
6. Tóm tắt cho người dùng: dài bao nhiêu giây (gốc → cắt), bỏ những gì, chỗ nào cần họ nghe lại.

Mẫu style gửi sẵn từ đầu thì tải / mở thử ngay trong lúc chờ bóc băng, để link hỏng được báo sớm.

## ⏸ Bước 2 — Người dùng duyệt bản cắt (BẮT BUỘC dừng)
Chưa duyệt xong thì không hỏi gì về style, không dựng. Đưa 2 cách:
- **Trang duyệt:** chạy nền `xmai.py duyet PROJ` → gửi link `http://localhost:8770/review.html`.
  Bấm 1 từ = cắt / lấy lại, bấm đúp = sửa chữ phụ đề, ô tick = bỏ cả cụm, video xem thử tự nhảy qua chỗ cắt.
  Bấm dừng = trang tự lấy mốc giờ trên bản đã cắt + đoạn đang nói; người dùng ghi chỗ cần sửa, "+ Thêm",
  "Copy tất cả" rồi dán vào chat. Dòng dán dạng `[4:26.3 · từ #1167 "…"] nội dung` → sửa theo id từ `#`.
  Người dùng bấm "Lưu chỉnh sửa" (gửi cả từ cắt / sửa LẪN ghi chú vào `work/edits.json`), nhắn "xong" →
  **đọc `notes` trong `work/edits.json` và xử lý từng dòng trước** → tắt server → `xmai.py lam-lai PROJ`.
  "xong" không có nghĩa là đã duyệt: còn ghi chú thì sửa, gửi lại bản cắt và chờ người dùng ok.
  (Mở file trực tiếp thì nút Lưu tải `edits.json` về — chép vào `work/edits.json` rồi `lam-lai`.)
- **Tự cắt trong CapCut:** `xmai.py capcut-cat PROJ --name "<Tên>"` → bản nháp "<Tên> · bản cắt" (video gốc cắt
  sẵn + phụ đề nháp). Người dùng cắt xong, **thoát hẳn CapCut**, nhắn "xong" → `xmai.py tu-capcut PROJ "<Tên>"`
  (đọc track video chính, dựng lại bản cắt; chữ sửa trong CapCut không được đọc về — sửa chữ dùng `--fix`).
- Gửi lại bản cắt mới (nén 720p nếu > 30 MB) và chờ người dùng nói ok.

## ⏸ Bước 3 — Phân tích mẫu và chốt style
1. Phân tích theo `references/phan-tich-style.md` → `style/style.md` + `style/frames/`.
2. Dựng **2–3 ảnh nháp** trên khung hình thật của video người dùng, mỗi ảnh một kiểu cảnh chính
   (`references/dung-video.md`). Xem lại ảnh cạnh khung mẫu trước khi gửi (chữ tràn, che mặt, sai font, lệch style).
3. Gửi trong MỘT tin nhắn, rồi chờ:
   - Tóm tắt style ngắn: chữ, màu, hình, chuyển cảnh, nhịp, âm thanh — chỗ nào là mình đề xuất, chỗ nào chưa làm
     giống được.
   - Ảnh nháp (đặt cạnh khung mẫu nếu có video mẫu).
   - **SFX:** mặc định hay theo mẫu (`references/sfx-va-nhip.md` §1).
   - **Storyboard:** có muốn xem trước từng cảnh trên trình duyệt trước khi render không?
   - Tư liệu còn thiếu (b-roll, logo, ảnh chụp màn hình, nhạc).
4. Người dùng góp ý → sửa `style/style.md` trước, rồi dựng lại ảnh.

## ⏸ Bước 4 — Storyboard (chỉ khi người dùng muốn)
Mục tiêu: nhìn trang là biết video sẽ ra sao, chốt hết rồi mới render. Nền trang đen trơn; màu nhấn + font lấy từ style.
1. Lên bố cục từng cảnh theo style: loại cảnh, lời, hình, chữ (font / màu / vị trí), chuyển động, chuyển cảnh,
   SFX dự kiến (kèm mã luật theo chế độ SFX đã chọn), và các câu cần người dùng chốt.
2. **Ảnh nháp cho MỌI cảnh**: chữ / đồ hoạ thật đặt lên khung hình thật. Cảnh chưa dựng được thì
   `"status": "todo"` + lý do (vd thiếu b-roll).
3. **Clip nháp CHỈ cho cảnh có chuyển động**: 540p, 2–4 s, render NỀN, khai `"clip"` + `"clip_pending": true` —
   trang tự hiện clip khi file xong. Người dùng muốn nhanh → bỏ clip. Claude soát bằng ảnh tĩnh.
4. Viết `storyboard/scenes.json` (định dạng ở đầu `scripts/storyboard.py`) → `xmai.py storyboard PROJ storyboard/scenes.json`
   → `storyboard/index.html` + `storyboard/storyboard_XX.jpg`. Xem lại các tờ JPG (chữ tràn, che mặt, ô trống).
5. Chạy nền `xmai.py duyet PROJ` → gửi link `http://localhost:8770/storyboard/index.html`.
   Người dùng xem trên điện thoại không mở được localhost → gửi các ảnh `storyboard_XX.jpg` vào chat.
6. Người dùng ghi góp ý dưới từng cảnh, bấm "Lưu góp ý", nhắn "xong storyboard" → đọc `storyboard/gop_y.json`
   (`canh` theo số cảnh + `chung`) → sửa → dựng lại ảnh / clip cảnh bị đổi → tạo lại trang. Người dùng ok mới render.

## Bước 5 — Dựng
1. Đọc `references/dung-video.md`, dựng từ `1_cat_tho.mp4` + `work/cut.json` + `style/style.md`.
2. SFX theo chế độ đã chọn ở Bước 3.
3. Kiểm tra trước khi giao: trích khung hình xem chữ tràn mép, che mặt, sai font; đặt cạnh khung mẫu xem còn lệch gì;
   đo âm (giọng vs SFX).
4. Liệt kê SFX đã chèn: mốc thời gian · tên file · mã luật (L…) hoặc mã sự kiện trong style. Nói ngắn chỗ chưa giống mẫu.

## ⏸ Bước 6 — Xuất (hỏi trước)
Hỏi: **"Xuất bản nháp CapCut, chỉ file final trong `out/`, hay cả hai?"** (xuất CapCut chạy trên Windows.)
- **Final:** `xmai.py xuat PROJ <video dựng xong> --noi-dung "<nội dung>" [--v 2]`.
- **CapCut:** thoát hẳn CapCut trước. Muốn chữ sửa được → viết `edit.json` (`references/dung-video.md` §4) →
  `xmai.py capcut PROJ --edit edit.json --name "<Tên>"`. Hiệu ứng không đưa sang CapCut được thì nói rõ.
  Cách còn lại: `xmai.py capcut PROJ --video <final> --name "<Tên>"` (video hoàn chỉnh + phụ đề sửa được;
  thêm `--no-subs` nếu chữ đã nằm trong video). Xuất lại cùng tên: bản cũ được đổi tên `(bak …)`.
- Báo đường dẫn file / tên bản nháp. Chưa mở thử CapCut được thì nói rõ.

## Bước 7 — Người dùng check bản final
Có file final → chạy nền `xmai.py duyet-final PROJ <video.mp4>` → gửi link `http://localhost:8773/review.html` và báo
trước là phải chờ bóc băng (video 16 phút mất vài phút trên CPU).
- Người dùng bấm dừng / tua tới chỗ cần sửa → trang lấy mốc giờ + đoạn đang nói → ghi chú, "+ Thêm",
  "Copy tất cả" → dán vào chat.
- Dòng dán dạng `Sửa bản final "<tên file>":` + `[final 5:00.0 · lời "…"] nội dung`. Giờ là giờ **của file final**
  (khác giờ bản cắt nếu bước dựng có thêm đoạn) → quy về cảnh theo timeline bản dựng. Lời do máy bóc băng, chỉ
  để định vị. Sửa đúng tên file được ghi.
- **Chỉ sửa và render lại đoạn có ghi chú** rồi ghép vào, không dựng lại cả video. Xuất bản mới bằng
  `xuat ... --v 2`, chạy lại `duyet-final` trên file mới.
- Người dùng ghi chú đòi cắt lời → cắt qua `sua` + `lam-lai`, không cắt riêng trên file final.
- Trang duyệt khác đang chạy cùng cổng → đổi `--port`.

## Video tiếp theo
Mỗi video là một dự án mới. Người dùng muốn dùng lại style của video trước → họ chỉ vào dự án đó, chép
`style/` và `work/build/` sang dự án mới rồi chỉnh.

## Bẫy đã biết
HEVC / CapCut đang mở / `tu-capcut` đổi tốc độ / câu kịch bản ngắn: `references/bay-da-biet.md`.
