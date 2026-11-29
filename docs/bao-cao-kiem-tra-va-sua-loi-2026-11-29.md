# Báo cáo kiểm tra toàn diện và khắc phục triệt để Pro Video Downloader v1.9.21 & Pin Bridge

Ngày kiểm tra: 29/11/2026  
Thư mục dự án: `E:\tg-downloader-ui`  
Lối tắt Desktop: `C:\Users\DELL\Desktop\Pro_VideoDownloader_HoangDuc.lnk` -> `E:\tg-downloader-ui\Pro_VideoDownloader_HoangDuc.exe`

## 1. Nguyên nhân gốc khiến người dùng báo lỗi không tải được và cổng tải bị lỗi

### A. Lỗi trên ứng dụng tải video (`Pro_VideoDownloader_HoangDuc.exe`)
1. **Lõi `yt-dlp` bị đóng băng quá cũ trong `.exe`**:
   - Bản GitHub `v1.9.20` (phát hành 23/08/2026, bản người dùng ngoài đang tải) đóng băng `yt-dlp 2026.08.19`.
   - Bản `.exe` cục bộ trên máy Founder (07/10/2026) đóng băng `yt-dlp 2026.09.16`.
   - Python 3.12 trên máy Founder dùng `yt-dlp 2026.10.26`.
   - YouTube mới thay đổi player JS (`b485e332`) cuối tháng 11/2026, khiến mọi bản `yt-dlp` trước `2026.11.23` lỗi ngay ở bước giải thử thách JS: `TypeError: a.addOnDisposeCallback is not a function` -> `Signature solving failed` -> `Requested format is not available`.
2. **Máy người dùng sạch thiếu JS runtime (`deno`/`node`) và thiếu `ffmpeg`**:
   - Từ 2026, `yt-dlp` bắt buộc có JS runtime để giải mã YouTube (mặc định chỉ bật `deno`, bỏ qua cả `node` nếu không khai báo `js_runtimes`). Khi máy không có JS runtime và không có `ffmpeg`, YouTube trả về 0 định dạng gộp sẵn (`prog=0`), gây lỗi `Requested format is not available` trên mọi video.
3. **Lỗi ép YouTube chạy `android` 360p lên đầu tiên (`app.py:1224`, `2443`)**:
   - Dù chọn 4K, 2K, 1080p hay MP3, app vẫn thử `youtube android` trước và ghi đè `format = 'best[ext=mp4]/best'`. Do YouTube bật SABR trên client `android`, gần như mọi video YouTube bị ép tụt xuống 360p (format 18), còn MP3 bị tải nhầm video MP4.
4. **Bản GitHub `v1.9.20` chưa có `pin_bridge` và chưa có `is_list_url`**:
   - Người dùng tải từ GitHub mở app lên không hề có cổng `8765/8766/8767` cho tiện ích Pinterest AutoPost.
   - Bản `.exe` cục bộ ngày 07/10 có `pin_bridge` cũ (trước NV-1160 ngày 16/10), chưa có cơ chế tự nhảy cổng `8765 -> 8766 -> 8767`.
5. **Các lỗi phụ gây treo hoặc báo sai trong `app.py`**:
   - Thanh tiến trình đứng im 0% khi `_percent_str` chứa mã màu ANSI hoặc `N/A`.
   - Thiếu `os.makedirs(self.download_path, exist_ok=True)` trước khi tải video/thumbnail.
   - Chỉ dựa vào `ydl.prepare_filename(info)` dễ báo nhầm `"File không tồn tại sau khi tải"` sau khi FFmpeg merge `.webm` sang `.mp4` hoặc tách `.mp3`.
   - `ensure_local_cobalt_running()` tự chạy `git clone` + `corepack pnpm install` (treo tới 360 giây) khi tải Instagram trên máy không có `E:\cobalt\api`.
   - Tải Thumbnail YouTube ép cứng `maxresdefault.jpg` gây HTTP 404 với video không có ảnh `maxresdefault` (không lùi về `sddefault`/`hqdefault`).
   - `running_browsers()` cache vĩnh viễn tới khi tắt app, nên đóng Chrome theo hướng dẫn vẫn không nhận ra Chrome đã đóng.
   - `coffee.png` ở thư mục gốc bị 0 byte; file `.spec` kéo cả `jedi`, `typeshed`, `yt_dlp_plugins` (`bgutil` ping chết cổng `4416`) làm file `.exe` phình lên 102 MB.

### B. Lỗi P0 trên cổng tải video Pin Bridge (`127.0.0.1:8765 / 8766 / 8767`)
1. **Lỗi chết người với tên file tiếng Việt (`pin_bridge.py:313`)**:
   - Header `Content-Disposition: inline; filename="{fname}"` ném `UnicodeEncodeError: 'latin-1' codec can't encode character` với mọi file tiếng Việt (đã tái hiện trực tiếp trên file `11 cảm xúc Xẻ tri ân lớn nhất năm Bích Phạm.mp4` trong `C:\Users\DELL\Downloads\LIVE\`).
   - Lỗi xảy ra sau khi đã ghi `HTTP/1.0 200 OK` và `Content-Length: 2996649647` vào buffer, rồi nhánh `except` nhồi tiếp JSON lỗi 115 byte vào body, làm Chrome/Pinterest AutoPost hỏng hoàn toàn luồng Tự Đăng video cục bộ.
2. **Tiến trình nền cũ và thiếu fallback**:
   - Tiến trình `pin_bridge.py` PID 12320 cũ chạy trong RAM với `yt-dlp 2026.10.26` bị lỗi YouTube.
   - Chưa truyền `js_runtimes`, chưa đọc file cookie người dùng đã nạp trong `~/.pro_video_downloader/`, chưa có fallback `tikwm` cho TikTok/Douyin, chưa có `platform_headers`, format chưa ưu tiên H.264/avc1 cho Pinterest, thiếu `daemon_threads = True` và `request_queue_size = 32`.

## 2. Các khắc phục triệt để đã triển khai (v1.9.21)

1. **Nâng cấp `yt-dlp` lên `2026.11.23`**.
2. **Tạo lõi dùng chung `downloader_core.py`** cho cả `app.py` và `pin_bridge.py`:
   - **Tích hợp sẵn `bin/qjs.exe` (QuickJS-ng v0.18.0, 1.87 MB)** ngay trong `.exe` làm JS runtime bảo đảm cho mọi máy người dùng (ưu tiên `deno` -> `node` -> `bun` -> `quickjs`).
   - **Cơ chế tự cập nhật lõi `yt-dlp` không cần build lại `.exe`** (`~/.pro_video_downloader/yt_dlp_live`, tải `.whl` từ PyPI có xác thực SHA256, kiểm tra tối đa mỗi 12 giờ hoặc ngay khi gặp lỗi extractor cũ).
   - **Cơ chế tự động phát hiện và tự tải `FFmpeg` nền** (`~/.pro_video_downloader/bin/ffmpeg.exe` từ PyPI `imageio-ffmpeg` xác thực SHA256) trên máy người dùng sạch chưa cài FFmpeg.
   - Bộ giải quyết file đầu ra `resolve_downloaded_file()`, bỏ mã màu ANSI, mã hóa `Content-Disposition` theo chuẩn RFC 5987 (`safe_content_disposition()`), cache `running_browsers(ttl=5.0)`.
3. **Sửa triệt để `pin_bridge.py` và khởi động lại dịch vụ nền trên cổng 8765**:
   - Khóa cờ `headers_sent`, dùng `safe_content_disposition()`, bổ sung đa tầng fallback (`default` -> `android_vr`/`android` hoặc `tikwm` -> cookie file -> browser cookie), `daemon_threads = True`, `request_queue_size = 32`.
   - Giữ nguyên danh sách cổng `[8765, 8766, 8767]` và chữ ký `/health` `{ok: true, ffmpeg: bool, port: int}` tương thích 100% với Pinterest AutoPost.
   - Đã dừng PID 12320 cũ và khởi động lại qua tác vụ nền `DG_PinBridge_AutoKeepAlive` (PID mới `22864`, ẩn hoàn toàn).
4. **Sửa triệt để `app.py` (v1.9.21), khôi phục `coffee.png` (1.03 MB), tối ưu `Pro_VideoDownloader_HoangDuc.spec` và build lại `.exe`**:
   - Đưa nhánh YouTube chất lượng cao kèm JS runtime lên đầu (đạt đúng 4K/2K/1080p/MP3).
   - Sửa progress bar, sửa Cobalt không treo, sửa Thumbnail fallback 404, sửa `apply_update.bat` có retry chống khóa file.
   - Đóng gói sạch không lẫn `jedi` hay `yt_dlp_plugins`: dung lượng `.exe` giảm từ **102 MB xuống 41.8 MB** (gọn hơn 2.4 lần).
   - Đã sao lưu bản cũ sang `Pro_VideoDownloader_HoangDuc.backup-before-1921-20261129.exe` và đồng bộ bản mới vào `E:\tg-downloader-ui\Pro_VideoDownloader_HoangDuc.exe`.

## 3. Bằng chứng kiểm chứng thực tế

- `python -m py_compile downloader_core.py pin_bridge.py app.py` -> `PY_COMPILE_OK`.
- `python E:\tg-downloader-ui\test_full_e2e.py` -> **14/14 PASS, 0 FAIL** (YouTube merged MP4, YouTube MP3, YouTube 4K 2160p, Clean PC mô phỏng chỉ dùng `qjs.exe`, TikTok via Pin Bridge, Cobalt fail fast 1.03s, Thumbnail 404 fallback, Content-Disposition latin-1).
- Kiểm tra trực tiếp cổng sống `http://127.0.0.1:8765`:
  - `/health`: `200 OK` (`yt_dlp: 2026.11.23`, `ffmpeg: true`, `port: 8765`, `js_runtimes: ["deno", "node", "quickjs"]`).
  - `/download` file tiếng Việt `11 cảm xúc Xẻ tri ân lớn nhất năm Bích Phạm.mp4`: `200 OK`, trả đúng dữ liệu MP4 (`ftypisom`) và header RFC 5987 (`filename*=UTF-8''...`).
  - `/download` YouTube thật (`jNQXAC9IVRw`): `200 OK`, 744,413 bytes MP4.
  - `/download` TikTok thật: `200 OK`, 1,707,091 bytes MP4.
  - Kiểm tra chống trùng cổng: `khoi_dong_bridge()` nhận đúng cổng 8765 đang chạy và thoát êm.
- Chạy `--self-test` trực tiếp trên file `.exe` đóng gói `E:\tg-downloader-ui\Pro_VideoDownloader_HoangDuc.exe`: xác nhận `frozen: true`, `app_version: 1.9.21`, `yt_dlp_version: 2026.11.23`, `qjs.exe` chạy từ `_MEIPASS`, `coffee.png` 1,036,746 bytes, `clean_pc_yt_ok: true`.

## 4. Việc cần Founder quyết định (không tự ý đăng công khai)

- Bản cục bộ trên máy Founder và cổng 8765 đã hoạt động sẵn sàng ngay lập tức.
- Để toàn bộ người dùng bên ngoài đang chạy `v1.9.20` tự động cập nhật lên `v1.9.21` (khi họ mở app), cần phát hành GitHub Release `v1.9.21` lên `Ducpt88/pro-video-downloader` (đã chuẩn bị sẵn `RELEASE_NOTES_1921.md`, `publish_1921.ps1` và đã kiểm tra `repo_seo_check.py` đạt **0 FAIL**).
