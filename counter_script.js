// ============================================================
// Google Apps Script — Pro Video Downloader
// Bản 2 (cho app 1.9.16+): giữ nguyên bộ đếm cũ, thêm active_now + announcement
// ============================================================
// CẤU TRÚC SHEET "Visits" (giữ y như bản đang chạy):
//   Cột A = Thời gian | Cột B = Device ID | Cột C = Event
//   Dòng 1 là tiêu đề, được bỏ qua tự động.
// ============================================================
// PHÁT THÔNG BÁO: mở sheet "Announcement", sửa cột Value, đổi enabled = TRUE.
// Mọi máy đang mở app nhận trong vòng 2 phút. Không cần build lại app.
// ============================================================

const SHEET_NAME = 'Visits';
const ANN_SHEET = 'Announcement';
const ACTIVE_WINDOW_MIN = 5;   // ping trong 5 phút gần nhất = đang online

function doGet(e) {
  return ContentService.createTextOutput(JSON.stringify(getStats()))
    .setMimeType(ContentService.MimeType.JSON);
}

function doPost(e) {
  try {
    const data = JSON.parse(e.postData.contents);
    const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(SHEET_NAME);
    if (!sheet) {
      return ContentService.createTextOutput(JSON.stringify({ error: "Sheet 'Visits' not found" }))
        .setMimeType(ContentService.MimeType.JSON);
    }
    sheet.appendRow([new Date(), data.device_id || 'unknown', data.event || 'open']);
    return ContentService.createTextOutput(JSON.stringify(getStats(sheet)))
      .setMimeType(ContentService.MimeType.JSON);
  } catch (err) {
    return ContentService.createTextOutput(JSON.stringify({ error: err.toString() }))
      .setMimeType(ContentService.MimeType.JSON);
  }
}

function getStats(sheetObj) {
  const sheet = sheetObj || SpreadsheetApp.getActiveSpreadsheet().getSheetByName(SHEET_NAME);
  if (!sheet) return { total_visits: 0, daily: [], active_now: 0 };

  const data = sheet.getDataRange().getValues();
  const rows = data.length > 1 && isNaN(new Date(data[0][0]).getTime()) ? data.slice(1) : data;

  const dailyMap = {};
  const activeDevices = {};
  const cutoff = Date.now() - ACTIVE_WINDOW_MIN * 60 * 1000;

  rows.forEach(row => {
    const dateObj = new Date(row[0]);
    if (!isNaN(dateObj.getTime())) {
      const dateStr = Utilities.formatDate(dateObj, Session.getScriptTimeZone(), "dd/MM");
      dailyMap[dateStr] = (dailyMap[dateStr] || 0) + 1;
      if (dateObj.getTime() >= cutoff && row[1]) activeDevices[row[1]] = true;
    }
  });

  const out = {
    total_visits: rows.length,
    daily: Object.keys(dailyMap).map(date => ({ date: date, count: dailyMap[date] })).slice(-30),
    active_now: Object.keys(activeDevices).length
  };

  const ann = getAnnouncement();
  if (ann) out.announcement = ann;
  return out;
}

// ------------------------------------------------------------
// Đọc thông báo từ sheet "Announcement" (2 cột: Key | Value)
// Hỏng ở đây thì trả null, tuyệt đối không được làm chết bộ đếm.
// ------------------------------------------------------------
function getAnnouncement() {
  try {
    const sh = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(ANN_SHEET);
    if (!sh) return null;

    const rows = sh.getDataRange().getValues();
    const cfg = {};
    for (let i = 1; i < rows.length; i++) {
      const k = String(rows[i][0] || '').trim();
      if (k) cfg[k] = rows[i][1];
    }

    if (String(cfg.enabled).toUpperCase() !== 'TRUE') return null;
    if (!cfg.id) return null;
    if (!cfg.title && !cfg.message) return null;

    const tz = Session.getScriptTimeZone();
    let until = '';
    if (cfg.until) {
      until = (cfg.until instanceof Date)
        ? Utilities.formatDate(cfg.until, tz, 'yyyy-MM-dd')
        : String(cfg.until).trim();
      const today = Utilities.formatDate(new Date(), tz, 'yyyy-MM-dd');
      if (until && today > until) return null;
    }

    return {
      id: String(cfg.id),
      kind: String(cfg.kind || 'info').toLowerCase(),
      title: String(cfg.title || ''),
      message: String(cfg.message || ''),
      cta_text: String(cfg.cta_text || ''),
      cta_url: String(cfg.cta_url || ''),
      cta2_text: String(cfg.cta2_text || ''),
      cta2_url: String(cfg.cta2_url || ''),
      until: until,
      time: Utilities.formatDate(new Date(), tz, 'yyyy-MM-dd HH:mm')
    };
  } catch (err) {
    return null;
  }
}

// ============================================================
// CHẠY MỘT LẦN: tạo sheet "Announcement" với mẫu điền sẵn.
// Chọn hàm này ở dropdown rồi bấm Run.
// ============================================================
function setupAnnouncementSheet() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let sh = ss.getSheetByName(ANN_SHEET);
  if (!sh) sh = ss.insertSheet(ANN_SHEET);
  sh.clear();

  const rows = [
    ['Key', 'Value', 'Ghi chú'],
    ['enabled', 'FALSE', 'TRUE = phát tin. FALSE = tắt hẳn.'],
    ['id', '2026-08-22-v1918', 'Đổi id = tin mới. Giữ nguyên = không hiện lại.'],
    ['kind', 'success', 'critical = băng đỏ | success = băng + toast | warning | info = chỉ vào chuông'],
    ['title', 'Bản 1.9.18 đã ra mắt', 'Dòng chữ chính'],
    ['message', 'Sửa lỗi tải TikTok/Douyin, thêm 12 nền tảng.', 'Dòng phụ trong toast'],
    ['cta_text', 'Website', 'Chữ nút 1. Bỏ trống = không có nút.'],
    ['cta_url', 'https://ducpt.com/autopin', 'Link nút 1'],
    ['cta2_text', 'Hỗ trợ', 'Chữ nút 2'],
    ['cta2_url', 'https://ducpt.com/contact', 'Link nút 2'],
    ['until', '2026-09-30', 'yyyy-MM-dd. Qua ngày này tin tự tắt.']
  ];
  sh.getRange(1, 1, rows.length, 3).setValues(rows);
  sh.getRange(1, 1, 1, 3).setFontWeight('bold');
  sh.setColumnWidth(1, 110);
  sh.setColumnWidth(2, 340);
  sh.setColumnWidth(3, 440);
  sh.setFrozenRows(1);
  Logger.log('Xong. Sheet "Announcement" da tao. Sua cot Value roi doi enabled = TRUE de phat tin.');
}
