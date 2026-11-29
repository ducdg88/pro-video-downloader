# Pro Video Downloader v1.9.21

Bản vá lớn xử lý triệt để lỗi không tải được video YouTube / đa nền tảng và lỗi cổng tải video Pin Bridge.

## Sửa lỗi triệt để

- **Khắc phục triệt để lỗi tải YouTube trên mọi máy người dùng.** Nâng lõi `yt-dlp` lên `2026.11.23` (vá lỗi đổi player JS `b485e332` / `addOnDisposeCallback`), đồng thời tích hợp sẵn **QuickJS-ng (`qjs.exe`, 1.87 MB)** ngay trong file `.exe` để máy sạch không có Deno hay Node vẫn giải mã YouTube mượt mà.
- **Tự động cập nhật lõi `yt-dlp` và tự cài `FFmpeg` nền.** App tự kiểm tra bản `yt-dlp` mới từ PyPI (xác thực SHA256) và tự tải `FFmpeg` tĩnh nếu máy chưa cài sẵn, giúp duy trì tải 1080p, 2K, 4K và MP3 lâu dài mà không bị chết mỗi khi YouTube hay TikTok thay đổi mã nguồn.
- **Sửa lỗi YouTube bị ép tụt xuống 360p.** Đưa nhánh tải chất lượng cao kèm JS runtime lên đầu thay vì ép chạy client `android` 360p trước; giữ đúng chất lượng 4K/2K/1080p/MP3 người dùng chọn.
- **Tích hợp đầy đủ và sửa lỗi P0 cổng tải video Pin Bridge (8765, 8766, 8767).**
  - Đóng gói đầy đủ Pin Bridge tự động nhảy cổng `8765 -> 8766 -> 8767` ngay trong bản `.exe` phát hành cho tiện ích Pinterest AutoPost.
  - Sửa triệt để lỗi tên file tiếng Việt gây hỏng HTTP header (`UnicodeEncodeError` latin-1) trên `/download` bằng chuẩn RFC 5987 (`filename*=UTF-8''...`).
  - Bổ sung fallback `tikwm`, đọc file cookie người dùng đã nạp, và hỗ trợ đa JS runtime cho Pin Bridge.
- **Sửa nhiều lỗi gây treo hoặc lỗi giả trong app:**
  - Sửa thanh tiến trình đứng im 0% do mã màu ANSI.
  - Sửa lỗi báo "File không tồn tại sau khi tải" sau khi ghép FFmpeg hoặc tách MP3.
  - Sửa lỗi treo hàng phút khi tải Instagram nếu máy không cài Cobalt cục bộ.
  - Sửa lỗi tải Thumbnail YouTube báo HTTP 404 khi video không có ảnh `maxresdefault.jpg` (tự lùi sang `sddefault` / `hqdefault`).
  - Khôi phục ảnh `coffee.png`, loại bỏ thư viện thừa khi đóng gói giúp file `.exe` gọn nhẹ hơn nhiều.
  - Gia cố script tự cập nhật `apply_update.bat` chống lỗi khóa file khi ghi đè.
