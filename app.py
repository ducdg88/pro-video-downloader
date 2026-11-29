import os, re, json, threading, time, tkinter as tk, urllib.request, urllib.parse, webbrowser, shutil, uuid, hashlib, sys, tempfile, subprocess
from tkinter import filedialog
import customtkinter as ctk
from PIL import Image
import downloader_core as dc

yt_dlp, YTDLP_SOURCE = dc.bootstrap_live_ytdlp()

HAS_FFMPEG = dc.has_ffmpeg()
APP_DIR = dc.APP_DIR
resource_path = dc.resource_path

DOWNLOAD_PATH = os.path.join(os.path.expanduser('~'), 'Downloads', 'VideoDownloader')
# --- App Data Path (Hidden) ---
DATA_DIR = os.path.join(os.path.expanduser('~'), '.pro_video_downloader')
if not os.path.exists(DATA_DIR): os.makedirs(DATA_DIR, exist_ok=True)

HISTORY_FILE = os.path.join(DATA_DIR, 'download_history.json')
CONFIG_FILE = os.path.join(DATA_DIR, 'config.json')
VISITS_FILE = os.path.join(DATA_DIR, 'visits.json')
DEVICE_ID_FILE = os.path.join(DATA_DIR, 'device_id.txt')
INSTAGRAM_COOKIE_FILE = os.path.join(DATA_DIR, 'instagram_cookies.txt')
BASE_VISITS = 228
USAGE_TOTAL_FLOOR = 228

# ============================================================
# COUNTER_API_URL: Dán URL Web App từ Google Apps Script vào đây
# (Sau khi Deploy > New deployment > Web App > Anyone)

# ============================================================
# COUNTER_API_URL: Dán URL Web App từ Google Apps Script vào đây
# (Sau khi Deploy > New deployment > Web App > Anyone)
# ============================================================
COUNTER_API_URL = "https://script.google.com/macros/s/AKfycbxIq7IRGgdarnzgl-EB8Hf5dZ36L4OKhJo6XoXwRlTexzPiIxo_IBuYYbTIhURQpFsILA/exec"

APP_VERSION = "1.9.21"
GITHUB_REPO = "Ducpt88/pro-video-downloader"

# ============================================================
# SKIN "NEON TURBO" (1.9.16) - bang mau dung chung toan app
# ============================================================
SK_WIN     = "#12121f"   # nen cua so
SK_PANEL   = "#171728"   # header, chart, khoi noi
SK_CARD    = "#1c1c30"   # o nhap, the noi tren panel
SK_BORDER  = "#2a3050"
SK_ACCENT  = "#00c39a"   # mint chinh
SK_ACC_HOV = "#00a888"
SK_ACC_INK = "#032a22"   # chu tren nen mint
SK_GOLD    = "#f0c070"
SK_TXT     = "#e6e8f2"
SK_DIM     = "#7b83a0"
SK_FAINT   = "#565e7d"
SK_SLATE   = "#252a44"   # nut phu, dropdown

# Kenh moi nguoi dung vao nhan thong bao
INVITE_TELEGRAM = "https://ducpt.com"
INVITE_FACEBOOK = "https://ducpt.com"

def load_visits():
    """Load visit records from local file."""
    try:
        if os.path.exists(VISITS_FILE):
            with open(VISITS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except: pass
    return []

def save_visits(visits):
    """Save visit records to local file."""
    try:
        with open(VISITS_FILE, 'w', encoding='utf-8') as f:
            json.dump(visits, f, ensure_ascii=False)
    except: pass

def record_visit(event_type='open'):
    """Record a visit: POST to Google Sheet API (centralized) + save locally.
       Automatically syncs any previously failed/offline visits."""
    visits = load_visits()
    
    # Thêm lượt truy cập mới vào máy (mặc định chưa đồng bộ)
    new_visit = {
        'event': event_type,
        'time': time.strftime('%Y-%m-%d %H:%M:%S'),
        'synced': False
    }
    visits.append(new_visit)
    save_visits(visits)

    api_result = None
    if COUNTER_API_URL:
        device_id = get_device_id()
        # Tìm tất cả những lượt chưa được đồng bộ (kể cả những ngày trước bị rớt mạng)
        unsynced_visits = [v for v in visits if not v.get('synced')]
        success_count = 0
        
        for v in unsynced_visits:
            try:
                payload = json.dumps({'device_id': device_id, 'event': v.get('event', 'open')}).encode('utf-8')
                req = urllib.request.Request(
                    COUNTER_API_URL,
                    data=payload,
                    headers={'Content-Type': 'application/json', 'User-Agent': 'ProVideoDownloader'}
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    api_result = json.loads(resp.read().decode('utf-8'))
                
                # Đánh dấu là đã đồng bộ thành công lên Google Sheet
                v['synced'] = True
                success_count += 1
            except Exception:
                # Nếu rớt mạng hoặc lỗi Google, dừng lại không cố gửi tiếp, để lần sau mở app gửi bù
                break
                
        if success_count > 0:
            save_visits(visits)

    return visits, api_result

def record_visits_batch(event_type='download', count=1):
    """Ghi 'count' luot trong MOT lan load+save roi dong bo 1 luot.
    Tranh O(n^2) doc/ghi file khi tai hang loat 50-100 video."""
    if count <= 0:
        return
    visits = load_visits()
    now = time.strftime('%Y-%m-%d %H:%M:%S')
    for _ in range(count):
        visits.append({'event': event_type, 'time': now, 'synced': False})
    save_visits(visits)
    if not COUNTER_API_URL:
        return
    device_id = get_device_id()
    changed = 0
    for v in [x for x in visits if not x.get('synced')]:
        try:
            payload = json.dumps({'device_id': device_id, 'event': v.get('event', 'open')}).encode('utf-8')
            req = urllib.request.Request(
                COUNTER_API_URL, data=payload,
                headers={'Content-Type': 'application/json', 'User-Agent': 'ProVideoDownloader'})
            with urllib.request.urlopen(req, timeout=5) as resp:
                resp.read()
            v['synced'] = True
            changed += 1
        except Exception:
            break
    if changed:
        save_visits(visits)

def fetch_global_stats():
    """GET tổng lượt sử dụng từ Google Sheet (tất cả users)."""
    if not COUNTER_API_URL:
        return None
    try:
        req = urllib.request.Request(
            COUNTER_API_URL,
            headers={'User-Agent': 'ProVideoDownloader'}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception:
        return None

def get_daily_breakdown_local(visits, base_visits=0, event_type=None):
    """Fallback: match the old usage counter: base count plus local events."""
    from datetime import datetime, timedelta
    weights = [1 + (i / 29) * 4 for i in range(30)]
    total_w = sum(weights)
    base_daily = [max(1, round(w / total_w * base_visits)) for w in weights] if base_visits > 0 else [0] * 30
    if base_visits > 0:
        base_daily[-1] += base_visits - sum(base_daily)
    daily = []
    for idx in range(30):
        d = datetime.now() - timedelta(days=29 - idx)
        date_str = d.strftime('%Y-%m-%d')
        label = d.strftime('%d/%m')
        real = sum(
            1 for v in visits
            if v.get('time', '').startswith(date_str)
            and (event_type is None or v.get('event') == event_type)
        )
        daily.append({'date': label, 'count': base_daily[idx] + real})
    return daily

def summarize_local_usage(visits):
    total = len(visits)
    opens = sum(1 for v in visits if v.get('event') == 'open')
    downloads = sum(1 for v in visits if v.get('event') == 'download')
    return {'total': total, 'opens': opens, 'downloads': downloads, 'usage': max(get_usage_total_floor(), BASE_VISITS + total)}

DONORS_FILE = resource_path('donors.json')

# Google Sheet URL (Published as CSV)
# Tạo Google Sheet → cột A = tên người donate
# File → Share → Publish to web → chọn Sheet1 + CSV → Publish → copy URL vào đây
DONORS_SHEET_URL = "https://docs.google.com/spreadsheets/d/1zdKjf5LgZYfctJC9BbvPv7U0E31p7HIGK4wlYF4gM_I/export?format=csv"

def load_donors():
    """Load donor names: try Google Sheet first, then local file."""
    # Try fetching from Google Sheet
    if DONORS_SHEET_URL:
        try:
            req = urllib.request.Request(DONORS_SHEET_URL, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=8) as resp:
                csv_text = resp.read().decode('utf-8')
            names = []
            for line in csv_text.strip().split('\n'):
                name = line.strip().strip('"').strip()
                if name and name.lower() != 'name' and name.lower() != 'tên':
                    names.append(name)
            if names:
                # Save to local file as cache
                try:
                    with open(DONORS_FILE, 'w', encoding='utf-8') as f:
                        json.dump(names, f, ensure_ascii=False)
                except: pass
                return names
        except: pass
    # Fallback: local file
    try:
        if os.path.exists(DONORS_FILE):
            with open(DONORS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except: pass
    return []

def get_device_id():
    """Generate or load a persistent unique device ID."""
    if os.path.exists(DEVICE_ID_FILE):
        try:
            with open(DEVICE_ID_FILE, 'r') as f:
                did = f.read().strip()
                if did: return did
        except: pass
    raw = f"{os.getenv('COMPUTERNAME', 'pc')}-{os.getenv('USERNAME', 'user')}-{uuid.getnode()}"
    device_id = hashlib.sha256(raw.encode()).hexdigest()[:16]
    try:
        with open(DEVICE_ID_FILE, 'w') as f: f.write(device_id)
    except: pass
    return device_id

def load_config():
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except: pass
    return {}

def save_config(data):
    try:
        current = load_config()
        current.update(data)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(current, f, ensure_ascii=False, indent=2)
    except: pass

def get_usage_total_floor():
    try:
        return max(USAGE_TOTAL_FLOOR, int(load_config().get('max_usage_total') or 0))
    except:
        return USAGE_TOTAL_FLOOR

def remember_usage_total(total):
    try:
        total = int(total or 0)
        if total > get_usage_total_floor():
            save_config({'max_usage_total': total})
    except:
        pass

def normalize_announcement(stats):
    """Boc khoi announcement tu API. Tra None neu khong co / het han / sai dinh dang."""
    try:
        if not isinstance(stats, dict):
            return None
        ann = stats.get('announcement')
        if not isinstance(ann, dict):
            return None
        if not ann.get('id') or not (ann.get('title') or ann.get('message')):
            return None
        until = str(ann.get('until') or '').strip()
        if until:
            if time.strftime('%Y-%m-%d') > until:
                return None
        return {
            'id': str(ann.get('id')),
            'kind': str(ann.get('kind') or 'info').lower(),
            'title': str(ann.get('title') or ''),
            'message': str(ann.get('message') or ''),
            'cta_text': str(ann.get('cta_text') or ''),
            'cta_url': str(ann.get('cta_url') or ''),
            'cta2_text': str(ann.get('cta2_text') or ''),
            'cta2_url': str(ann.get('cta2_url') or ''),
            'time': str(ann.get('time') or time.strftime('%Y-%m-%d %H:%M')),
        }
    except Exception:
        return None

def get_active_now(stats):
    """So may dang mo app trong 5 phut gan nhat, theo API. None neu API chua tra."""
    try:
        v = stats.get('active_now')
        if v is None:
            return None
        v = int(v)
        return v if v >= 0 else None
    except Exception:
        return None

def get_seen_announcement():
    try:
        return str(load_config().get('last_seen_announcement') or '')
    except Exception:
        return ''

def remember_announcement(ann_id):
    try:
        save_config({'last_seen_announcement': str(ann_id or '')})
    except Exception:
        pass

def load_notif_history():
    try:
        h = load_config().get('notif_history')
        return h if isinstance(h, list) else []
    except Exception:
        return []

def push_notif_history(ann):
    """Luu tin vao bang chuong, moi id chi mot lan, giu 20 tin gan nhat."""
    try:
        hist = load_notif_history()
        if any(x.get('id') == ann.get('id') for x in hist):
            return hist
        hist.insert(0, {
            'id': ann.get('id'),
            'title': ann.get('title'),
            'message': ann.get('message'),
            'time': ann.get('time'),
        })
        hist = hist[:20]
        save_config({'notif_history': hist})
        return hist
    except Exception:
        return load_notif_history()

def normalize_global_stats(stats):
    """Return trusted global counter data from the central API, or None."""
    try:
        if not isinstance(stats, dict) or 'error' in stats:
            return None
            
        # Use only API visits for the global total to ensure 100% sync across all users worldwide
        api_visits = int(stats.get('total_visits', 0))
        total_visits = api_visits
        
        # Never let the displayed counter go backward, but still allow the API
        # count to move it forward as soon as it exceeds the cached floor.
        total = max(get_usage_total_floor(), BASE_VISITS + total_visits)
        
        # Merge API daily with fake base curve to keep the chart beautiful
        api_daily = stats.get('daily') or []
        api_dict = {d['date']: d['count'] for d in api_daily}
        
        # For the chart curve, we can still use floor to keep the base curve smooth
        floor = get_usage_total_floor()
        effective_base = max(BASE_VISITS, floor - len(load_visits()))
        base_curve = get_daily_breakdown_local(load_visits(), effective_base, event_type=None)
        
        merged_daily = []
        for b in base_curve:
            date_label = b['date']
            count = b['count'] + api_dict.get(date_label, 0)
            merged_daily.append({'date': date_label, 'count': count})

        return {
            'total': total,
            'daily': merged_daily
        }
    except:
        return None

PLATFORMS = "YouTube • TikTok • Douyin • Facebook • Instagram • Threads • Twitter/X • Reddit • Pinterest • Bilibili • Weibo • Xiaohongshu • Kuaishou • Vimeo • Twitch • SoundCloud • 1000+ sites"

def load_history():
    try:
        if os.path.exists(HISTORY_FILE):
            with open(HISTORY_FILE, "r", encoding="utf-8") as f: return json.load(f)
    except: pass
    return []

def save_history(data):
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f: json.dump(data[-500:], f, ensure_ascii=False, indent=2)
    except: pass

# Format khi co ffmpeg: tai rieng video+audio roi merge -> chat luong cao nhat
_FMT_FFMPEG = {
    "Tốt Nhất (Best)": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best",
    "4K (2160p)":       "bestvideo[height<=2160][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=2160]+bestaudio/best[height<=2160]/best",
    "2K (1440p)":       "bestvideo[height<=1440][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1440]+bestaudio/best[height<=1440]/best",
    "1080p":            "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1080]+bestaudio/best[height<=1080]/best",
    "720p":             "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=720]+bestaudio/best[height<=720]/best",
    "480p":             "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=480]+bestaudio/best[height<=480]/best",
    "Chỉ Lấy Nhạc (MP3)": "bestaudio/best",
}
# Format khi KHONG co ffmpeg: chi dung file da pre-merged, co fallback /best de khong bao loi format
_FMT_NOFFMPEG = {
    "Tốt Nhất (Best)": "best[ext=mp4]/best[ext=webm]/best",
    "4K (2160p)":       "best[height<=2160][ext=mp4]/best[height<=2160]/best[ext=mp4]/best",
    "2K (1440p)":       "best[height<=1440][ext=mp4]/best[height<=1440]/best[ext=mp4]/best",
    "1080p":            "best[height<=1080][ext=mp4]/best[height<=1080]/best[ext=mp4]/best",
    "720p":             "best[height<=720][ext=mp4]/best[height<=720]/best[ext=mp4]/best",
    "480p":             "best[height<=480][ext=mp4]/best[height<=480]/best[ext=mp4]/best",
    "Chỉ Lấy Nhạc (MP3)": "bestaudio/best",
}
def get_format_map():
    return _FMT_FFMPEG if dc.has_ffmpeg() else _FMT_NOFFMPEG
FORMAT_MAP = get_format_map()

def clean_filename(raw, fallback_id="x"):
    if not raw or len(raw) < 3: raw = f"video_{fallback_id}"
    if len(raw) > 150: raw = raw[:150]
    c = re.sub(r'[\\/*?:"<>|]', " ", raw)
    return " ".join(c.split()).strip() or f"video_{fallback_id}"

URL_RE = re.compile(r'https?://[^\s<>"\']+', re.I)
TRAILING_URL_CHARS = '.,;:)\\]}>\'",。;:)】》、…'

PLATFORM_HINTS = [
    (('douyin.com', 'iesdouyin.com'), 'Douyin'),
    (('tiktok.com', 'vm.tiktok.com'), 'TikTok'),
    (('youtube.com', 'youtu.be'), 'YouTube'),
    (('facebook.com', 'fb.watch'), 'Facebook'),
    (('instagram.com',), 'Instagram'),
    (('twitter.com', 'x.com'), 'Twitter/X'),
    (('reddit.com', 'redd.it', 'v.redd.it', 'redditmedia.com'), 'Reddit'),
    (('vimeo.com',), 'Vimeo'),
    (('dailymotion.com', 'dai.ly'), 'Dailymotion'),
    (('bilibili.com', 'b23.tv'), 'Bilibili'),
    (('twitch.tv',), 'Twitch'),
    (('soundcloud.com',), 'SoundCloud'),
    (('threads.net', 'threads.com'), 'Threads'),
    (('pinterest.com', 'pin.it'), 'Pinterest'),
    (('kuaishou.com', 'chenzhongtech.com'), 'Kuaishou'),
    (('xiaohongshu.com', 'xhslink.com'), 'Xiaohongshu'),
    (('weibo.com', 'weibo.cn'), 'Weibo'),
    (('linkedin.com',), 'LinkedIn'),
    (('tumblr.com',), 'Tumblr'),
    (('rumble.com',), 'Rumble'),
    (('odysee.com',), 'Odysee'),
    (('vk.com', 'vkvideo.ru'), 'VK'),
    (('likee.video', 'likee.com'), 'Likee'),
    (('snapchat.com',), 'Snapchat'),
]

DEFAULT_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125 Safari/537.36'

# Slug dùng cho tên file cookie riêng từng nền tảng: <slug>_cookies.txt
PLATFORM_SLUGS = {
    'YouTube': 'youtube', 'TikTok': 'tiktok', 'Douyin': 'douyin', 'Facebook': 'facebook',
    'Instagram': 'instagram', 'Twitter/X': 'twitter', 'Reddit': 'reddit', 'Vimeo': 'vimeo',
    'Dailymotion': 'dailymotion', 'Bilibili': 'bilibili', 'Twitch': 'twitch',
    'SoundCloud': 'soundcloud', 'Threads': 'threads', 'Pinterest': 'pinterest',
    'Kuaishou': 'kuaishou', 'Xiaohongshu': 'xiaohongshu', 'Weibo': 'weibo',
    'LinkedIn': 'linkedin', 'Tumblr': 'tumblr', 'Rumble': 'rumble', 'Odysee': 'odysee',
    'VK': 'vk', 'Likee': 'likee', 'Snapchat': 'snapchat',
}

# Referer/Origin bắt buộc cho các nền tảng chặn hotlink
PLATFORM_REFERERS = {
    'Douyin': 'https://www.douyin.com/',
    'TikTok': 'https://www.tiktok.com/',
    'Instagram': 'https://www.instagram.com/',
    'Facebook': 'https://www.facebook.com/',
    'Twitter/X': 'https://x.com/',
    'Threads': 'https://www.threads.net/',
    'Bilibili': 'https://www.bilibili.com/',
    'Weibo': 'https://weibo.com/',
    'Xiaohongshu': 'https://www.xiaohongshu.com/',
    'Kuaishou': 'https://www.kuaishou.com/',
    'Pinterest': 'https://www.pinterest.com/',
}

# Nền tảng có thể cần cookie đăng nhập / cookie khách
COOKIE_PLATFORMS = {
    'Douyin', 'TikTok', 'Instagram', 'Facebook', 'Twitter/X', 'Reddit', 'Bilibili',
    'Threads', 'Weibo', 'Xiaohongshu', 'Kuaishou', 'Pinterest', 'LinkedIn', 'YouTube',
    'Vimeo', 'Dailymotion',
}

CN_PLATFORMS = {'Douyin', 'Bilibili', 'Weibo', 'Xiaohongshu', 'Kuaishou'}

# Nhận diện nền tảng từ nội dung file cookie người dùng import
COOKIE_DOMAIN_HINTS = [
    ('douyin', 'douyin'), ('tiktok', 'tiktok'), ('instagram', 'instagram'),
    ('facebook', 'facebook'), ('twitter', 'twitter'), ('x.com', 'twitter'),
    ('reddit', 'reddit'), ('bilibili', 'bilibili'), ('youtube', 'youtube'),
    ('threads', 'threads'), ('weibo', 'weibo'), ('xiaohongshu', 'xiaohongshu'),
    ('kuaishou', 'kuaishou'), ('pinterest', 'pinterest'),
]

PREFERRED_DOUYIN_COOKIE_SPECS = [
    ('chrome', 'Profile 13'),
    ('chrome', 'Default'),
    ('edge', 'Default'),
    ('firefox',),
]

PREFERRED_INSTAGRAM_COOKIE_SPECS = [
    ('chrome', 'Default'),
    ('edge', 'Default'),
    ('firefox',),
]
INSTAGRAM_MAX_COOKIE_PROFILES_PER_BROWSER = 2

def extract_urls(text):
    urls = []
    seen = set()
    for match in URL_RE.findall(text or ''):
        url = match.strip().replace('&amp;', '&')
        for sep in (',', '。', ';', '、', ')', '】', '》', '…'):
            url = url.split(sep, 1)[0]
        url = url.rstrip(TRAILING_URL_CHARS)
        url = normalize_url(url)
        if url and url not in seen:
            seen.add(url)
            urls.append(url)
    return urls

def normalize_url(url):
    try:
        parsed = urllib.parse.urlparse(url)
        host = parsed.netloc.lower()
        parts = [p for p in parsed.path.split('/') if p]
        if host in ('www.douyin.com', 'douyin.com') and len(parts) == 1 and not parsed.query:
            token = parts[0]
            if token not in ('video', 'user', 'search', 'discover'):
                return f"https://v.douyin.com/{token}/"
    except:
        pass
    return url

def detect_platform(value, info=None):
    hay = f"{value or ''} {info.get('extractor', '') if info else ''} {info.get('extractor_key', '') if info else ''}".lower()
    for needles, name in PLATFORM_HINTS:
        if any(n in hay for n in needles):
            return name
    if info:
        extractor = info.get('extractor_key') or info.get('extractor')
        if extractor:
            return str(extractor).split(':')[0]
    return 'yt-dlp'

def is_douyin_url(url):
    return detect_platform(url) == 'Douyin'

def is_instagram_url(url):
    return detect_platform(url) == 'Instagram'

def platform_headers(platform):
    """Header chuẩn cho từng nền tảng (Referer/Origin/Accept-Language)."""
    headers = {'User-Agent': DEFAULT_UA}
    referer = PLATFORM_REFERERS.get(platform)
    if referer:
        headers['Referer'] = referer
        headers['Origin'] = referer.rstrip('/')
    if platform in CN_PLATFORMS:
        headers['Accept-Language'] = 'zh-CN,zh;q=0.9,en;q=0.8,vi;q=0.7'
    else:
        headers['Accept-Language'] = 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7'
    return headers

def douyin_headers():
    return platform_headers('Douyin')

def instagram_headers():
    return platform_headers('Instagram')

def instagram_shortcode(url):
    match = re.search(r'instagram\.com/(?:p|tv|reel|reels)/([A-Za-z0-9_-]+)', url or '', re.I)
    return match.group(1) if match else ''

def instagram_shortcode_to_media_id(shortcode):
    alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
    media_id = 0
    for char in shortcode:
        if char not in alphabet:
            return ''
        media_id = media_id * 64 + alphabet.index(char)
    return str(media_id)

def instagram_public_request(url, headers=None):
    req_headers = instagram_headers()
    req_headers.update({
        'Accept': '*/*',
        'X-IG-App-ID': '936619743392459',
        'X-ASBD-ID': '198387',
        'X-IG-WWW-Claim': '0',
    })
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode('utf-8', errors='replace')

def find_media_url_in_json(value, key_hint=''):
    if isinstance(value, dict):
        priority = ('url', 'download_url', 'downloadUrl', 'video_url', 'videoUrl', 'media_url', 'mediaUrl')
        for key in priority:
            if key in value:
                found = find_media_url_in_json(value[key], key)
                if found:
                    return found
        for key, item in value.items():
            found = find_media_url_in_json(item, key)
            if found:
                return found
    elif isinstance(value, list):
        for item in value:
            found = find_media_url_in_json(item, key_hint)
            if found:
                return found
    elif isinstance(value, str) and value.startswith(('http://', 'https://')):
        low_key = (key_hint or '').lower()
        low_value = value.lower()
        if (
            'thumb' not in low_key
            and 'image' not in low_key
            and ('video' in low_key or 'download' in low_key or '.mp4' in low_value or 'cdninstagram' in low_value or '/tunnel' in low_value)
        ):
            return value
    return None

def local_cobalt_alive():
    """Cobalt nội bộ đang chạy sẵn hay không (không tự cài đặt)."""
    try:
        urllib.request.urlopen('http://127.0.0.1:9000/', timeout=1).close()
        return True
    except:
        return False

def resolver_providers(platform=None):
    """Danh sách resolver ngoài (cobalt / API tự dựng) dùng chung cho mọi nền tảng."""
    cfg = load_config()
    providers = []
    is_ig = platform == 'Instagram'

    cobalt_url = (
        (os.environ.get('INSTAGRAM_COBALT_API_URL') if is_ig else None)
        or os.environ.get('COBALT_API_URL')
        or (cfg.get('instagram_cobalt_api_url') if is_ig else None)
        or cfg.get('cobalt_api_url')
    )
    if cobalt_url:
        providers.append({
            'kind': 'cobalt',
            'url': cobalt_url,
            'auth': (os.environ.get('INSTAGRAM_COBALT_AUTH') if is_ig else None) or os.environ.get('COBALT_API_AUTH') or (cfg.get('instagram_cobalt_auth') if is_ig else None) or cfg.get('cobalt_api_auth'),
        })
    elif is_ig and ensure_local_cobalt_running():
        providers.append({'kind': 'cobalt', 'url': 'http://127.0.0.1:9000/', 'auth': None})
    elif local_cobalt_alive():
        providers.append({'kind': 'cobalt', 'url': 'http://127.0.0.1:9000/', 'auth': None})

    generic_url = (
        (os.environ.get('INSTAGRAM_RESOLVER_URL') if is_ig else None)
        or os.environ.get('RESOLVER_URL')
        or (cfg.get('instagram_resolver_url') if is_ig else None)
        or cfg.get('resolver_url')
    )
    if generic_url:
        providers.append({
            'kind': 'generic',
            'url': generic_url,
            'auth': (os.environ.get('INSTAGRAM_RESOLVER_AUTH') if is_ig else None) or os.environ.get('RESOLVER_AUTH') or (cfg.get('instagram_resolver_auth') if is_ig else None) or cfg.get('resolver_auth'),
        })
    return providers

def external_resolver_info(url, platform=None):
    """Hỏi resolver ngoài để lấy link media trực tiếp cho bất kỳ nền tảng nào."""
    platform = platform or detect_platform(url)
    for provider in resolver_providers(platform):
        try:
            if provider['kind'] == 'cobalt' and '127.0.0.1:9000' in provider.get('url', ''):
                ensure_local_cobalt_running()
            headers = {'Accept': 'application/json', 'Content-Type': 'application/json'}
            if provider.get('auth'):
                headers['Authorization'] = provider['auth']
            if provider['kind'] == 'cobalt':
                endpoint = provider['url'].rstrip('/') + '/'
                payload = {
                    'url': url,
                    'downloadMode': 'auto',
                    'videoQuality': '1080',
                    'filenameStyle': 'basic',
                }
            else:
                endpoint = provider['url']
                payload = {'url': url}
            req = urllib.request.Request(endpoint, data=json.dumps(payload).encode('utf-8'), headers=headers, method='POST')
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode('utf-8', errors='replace'))
            direct_url = find_media_url_in_json(data)
            if direct_url:
                tag = instagram_shortcode(url) if platform == 'Instagram' else ''
                tag = tag or re.sub(r'[^A-Za-z0-9]+', '_', (urllib.parse.urlparse(url).path or '').strip('/'))[-40:] or 'video'
                title = f'{platform} {tag}'
                return {
                    'id': tag,
                    'title': title,
                    'fulltitle': title,
                    'uploader': provider['kind'],
                    'direct_url': direct_url,
                    'source': provider['kind'],
                }
        except:
            continue
    return None

def instagram_external_resolver_info(url):
    return external_resolver_info(url, 'Instagram')

def resolver_configured(platform=None):
    return bool(resolver_providers(platform))

def instagram_resolver_configured():
    cfg = load_config()
    return bool(
        os.environ.get('INSTAGRAM_COBALT_API_URL')
        or os.environ.get('COBALT_API_URL')
        or cfg.get('instagram_cobalt_api_url')
        or cfg.get('cobalt_api_url')
        or os.environ.get('INSTAGRAM_RESOLVER_URL')
        or cfg.get('instagram_resolver_url')
    )

def ensure_local_cobalt_running():
    """Only use local Cobalt if already running or already installed on disk (never git-clone/pnpm-install at runtime)."""
    if local_cobalt_alive():
        return True
    candidates = []
    env_dir = os.environ.get('COBALT_API_DIR')
    if env_dir:
        candidates.append(env_dir)
    drive = os.path.splitdrive(APP_DIR)[0]
    if drive:
        candidates.append(os.path.join(drive + os.sep, 'cobalt', 'api'))
    candidates.append(os.path.join(DATA_DIR, 'cobalt', 'api'))
    cobalt_api_dir = next((p for p in candidates if os.path.isdir(p)), None)
    if not cobalt_api_dir:
        return False
    cobalt_root = os.path.dirname(cobalt_api_dir)
    if not os.path.isdir(os.path.join(cobalt_api_dir, 'node_modules')) and not os.path.isdir(os.path.join(cobalt_root, 'node_modules')):
        return False
    try:
        env_path = os.path.join(cobalt_api_dir, '.env')
        if not os.path.exists(env_path):
            with open(env_path, 'w', encoding='utf-8') as f:
                f.write('API_URL=http://127.0.0.1:9000/\nAPI_PORT=9000\nAPI_LISTEN_ADDRESS=127.0.0.1\n')
    except:
        pass
    try:
        subprocess.Popen(
            ['cmd', '/c', 'corepack pnpm start'],
            cwd=cobalt_api_dir,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        for _ in range(12):
            time.sleep(0.5)
            if local_cobalt_alive():
                return True
    except:
        pass
    return False

def browser_has_instagram_session_cookie():
    roots = [
        os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Google', 'Chrome', 'User Data'),
        os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'Edge', 'User Data'),
    ]
    for root in roots:
        if not os.path.isdir(root):
            continue
        try:
            profile_names = os.listdir(root)
        except:
            continue
        for name in profile_names:
            if name != 'Default' and not name.startswith('Profile '):
                continue
            db = os.path.join(root, name, 'Network', 'Cookies')
            if not os.path.exists(db):
                continue
            try:
                import sqlite3
                con = sqlite3.connect(f'file:{db}?mode=ro', uri=True, timeout=1)
                count = con.execute(
                    "select count(*) from cookies where host_key like '%instagram%' and name='sessionid'"
                ).fetchone()[0]
                con.close()
                if count:
                    return True
            except:
                pass
    return False

def instagram_missing_reason():
    if instagram_resolver_configured():
        return "Resolver Instagram da cau hinh nhung khong tra ve link tai. Hay kiem tra endpoint/API key."
    if instagram_cookie_files():
        return "Da co file cookie Instagram nhung khong tai duoc. Cookie co the het han, hay nap lai cookie moi."
    if browser_has_instagram_session_cookie():
        return "Trinh duyet co session Instagram. Bam IG LOGIN -> Dung trinh duyet; neu van loi, dong tat ca Chrome roi thu lai."
    return "Chua co resolver va chua thay sessionid Instagram trong Chrome/Edge. Can dang nhap Instagram tren trinh duyet hoac cau hinh resolver/proxy."

def instagram_parse_public_item(item, shortcode):
    if not item:
        return None
    caption = item.get('caption') or {}
    title = ''
    if isinstance(caption, dict):
        title = caption.get('text') or ''
    user = item.get('user') or {}
    title = title.splitlines()[0][:120] if title else f"Instagram {shortcode}"
    versions = item.get('video_versions') or []
    if not versions:
        return None
    best = max(versions, key=lambda v: (v.get('height') or 0) * (v.get('width') or 0))
    return {
        'id': shortcode,
        'title': title,
        'fulltitle': title,
        'uploader': user.get('username') or 'instagram',
        'direct_url': best.get('url'),
    }

def instagram_public_info(url):
    external = instagram_external_resolver_info(url)
    if external:
        return external

    shortcode = instagram_shortcode(url)
    if not shortcode:
        return None

    media_id = instagram_shortcode_to_media_id(shortcode)
    if media_id:
        try:
            instagram_public_request(f'https://www.instagram.com/reel/{shortcode}/')
        except:
            pass
        try:
            data = json.loads(instagram_public_request(f'https://i.instagram.com/api/v1/media/{media_id}/info/'))
            items = data.get('items') or []
            result = instagram_parse_public_item(items[0] if items else None, shortcode)
            if result and result.get('direct_url'):
                return result
        except:
            pass

    variables = {
        'shortcode': shortcode,
        'child_comment_count': 0,
        'fetch_comment_count': 0,
        'parent_comment_count': 0,
        'has_threaded_comments': False,
    }
    try:
        query = urllib.parse.quote(json.dumps(variables, separators=(',', ':')))
        data = json.loads(instagram_public_request(
            f'https://www.instagram.com/graphql/query/?doc_id=8845758582119845&variables={query}',
            {'X-Requested-With': 'XMLHttpRequest'}
        ))
        media = ((data.get('data') or {}).get('xdt_shortcode_media') or {})
        video_url = media.get('video_url')
        if video_url:
            edges = ((media.get('edge_media_to_caption') or {}).get('edges') or [])
            title = (((edges[0] or {}).get('node') or {}).get('text') if edges else '') or f"Instagram {shortcode}"
            title = title.splitlines()[0][:120]
            return {'id': shortcode, 'title': title, 'fulltitle': title, 'uploader': 'instagram', 'direct_url': video_url}
    except:
        pass

    return None

def instagram_public_download(url, path_template):
    info = instagram_public_info(url)
    direct_url = (info or {}).get('direct_url')
    if not direct_url:
        return None, None
    path = path_template.replace('%(ext)s', 'mp4')
    download_binary(direct_url, path, referer='https://www.instagram.com/')
    return info, path

def browser_profile_dirs(browser):
    if browser == 'chrome':
        root = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Google', 'Chrome', 'User Data')
    elif browser == 'edge':
        root = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft', 'Edge', 'User Data')
    else:
        return []
    if not os.path.isdir(root):
        return []
    profiles = []
    for name in os.listdir(root):
        path = os.path.join(root, name)
        if not os.path.isdir(path):
            continue
        if name != 'Default' and not name.startswith('Profile '):
            continue
        cookie_paths = [
            os.path.join(path, 'Network', 'Cookies'),
            os.path.join(path, 'Cookies'),
        ]
        if any(os.path.exists(p) for p in cookie_paths):
            try:
                mtime = max(os.path.getmtime(p) for p in cookie_paths if os.path.exists(p))
            except:
                mtime = 0
            profiles.append((mtime, name))
    profiles.sort(reverse=True)
    return [name for _, name in profiles]

def douyin_cookie_specs():
    specs = []
    seen = set()
    def add(spec):
        if spec not in seen:
            seen.add(spec)
            specs.append(spec)
    for spec in PREFERRED_DOUYIN_COOKIE_SPECS:
        add(spec)
    for browser in ('chrome', 'edge'):
        for profile in browser_profile_dirs(browser)[:8]:
            add((browser, profile))
    add(('firefox',))
    return order_specs_by_availability(specs)

def instagram_cookie_specs():
    specs = []
    seen = set()
    def add(spec):
        if spec not in seen:
            seen.add(spec)
            specs.append(spec)
    for browser in ('chrome', 'edge'):
        for profile in browser_profile_dirs(browser)[:INSTAGRAM_MAX_COOKIE_PROFILES_PER_BROWSER]:
            add((browser, profile))
    for spec in PREFERRED_INSTAGRAM_COOKIE_SPECS:
        add(spec)
    return order_specs_by_availability(specs)

def cookie_search_dirs():
    home = os.path.expanduser('~')
    return [
        DATA_DIR,
        APP_DIR,
        os.path.join(home, 'Downloads'),
        os.path.join(home, 'Pictures'),
        os.path.join(home, 'Desktop'),
    ]

def platform_cookie_files(platform):
    """Tìm file cookie thủ công cho nền tảng: <slug>_cookies.txt, cookies_<slug>.txt, cookies.txt."""
    slug = PLATFORM_SLUGS.get(platform, '')
    names = []
    if slug:
        names += [f'{slug}_cookies.txt', f'cookies_{slug}.txt']
    names.append('cookies.txt')
    files = []
    seen = set()
    for folder in cookie_search_dirs():
        for name in names:
            path = os.path.join(folder, name)
            key = os.path.normcase(path)
            if key in seen:
                continue
            seen.add(key)
            try:
                if os.path.isfile(path) and os.path.getsize(path) > 0:
                    files.append(path)
            except:
                pass
    return files

def instagram_cookie_files():
    return platform_cookie_files('Instagram')

def detect_cookie_slug(path):
    """Đoán nền tảng của một file cookies.txt dựa trên domain xuất hiện nhiều nhất."""
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            text = f.read(300000).lower()
    except:
        return ''
    best, best_count = '', 0
    for needle, slug in COOKIE_DOMAIN_HINTS:
        count = text.count(needle)
        if count > best_count:
            best, best_count = slug, count
    return best

_TIKWM_LOCK = threading.Lock()
_TIKWM_LAST = [0.0]

def tikwm_info(url):
    """Nguồn phụ cho TikTok: tikwm trả link HD không logo, không cần cookie."""
    for api in ('https://www.tikwm.com/api/', 'https://tikwm.com/api/'):
        try:
            with _TIKWM_LOCK:
                wait = 1.3 - (time.time() - _TIKWM_LAST[0])
                if wait > 0:
                    time.sleep(wait)
                _TIKWM_LAST[0] = time.time()
            body = urllib.parse.urlencode({'url': url, 'hd': '1'}).encode('utf-8')
            req = urllib.request.Request(api, data=body, headers={
                'User-Agent': DEFAULT_UA,
                'Content-Type': 'application/x-www-form-urlencoded',
                'Accept': 'application/json',
            })
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode('utf-8', errors='replace'))
            if payload.get('code') != 0:
                continue
            data = payload.get('data') or {}
            direct_url = data.get('hdplay') or data.get('play') or data.get('wmplay')
            if not direct_url:
                continue
            if direct_url.startswith('/'):
                direct_url = 'https://www.tikwm.com' + direct_url
            vid = str(data.get('id') or '')
            title = (data.get('title') or '').splitlines()[0][:120] or f'tiktok_{vid}'
            author = data.get('author') or {}
            return {
                'id': vid,
                'title': title,
                'fulltitle': title,
                'uploader': (author.get('unique_id') if isinstance(author, dict) else '') or 'tikwm',
                'direct_url': direct_url,
                'source': 'tikwm',
            }
        except:
            continue
    return None

def fallback_resolve(url, platform=None):
    """Thử lần lượt các nguồn phụ khi yt-dlp bó tay."""
    platform = platform or detect_platform(url)
    if platform == 'Instagram':
        info = instagram_public_info(url)
        if info and info.get('direct_url'):
            info.setdefault('source', 'instagram-public')
            return info
    if platform in ('TikTok', 'Douyin'):
        info = tikwm_info(url)
        if info and info.get('direct_url'):
            return info
    info = external_resolver_info(url, platform)
    if info and info.get('direct_url'):
        return info
    return None

def fallback_download(url, path_template, platform=None):
    """Tải trực tiếp từ nguồn phụ. Trả về (info, path) hoặc (None, None)."""
    platform = platform or detect_platform(url)
    info = fallback_resolve(url, platform)
    direct_url = (info or {}).get('direct_url')
    if not direct_url:
        return None, None
    path = path_template.replace('%(ext)s', 'mp4')
    download_binary(direct_url, path, referer=PLATFORM_REFERERS.get(platform))
    return info, path

def platform_error_hint(platform, last_err):
    """Thông báo lỗi tiếng Việt kèm hướng xử lý cho từng nền tảng."""
    low = (last_err or '').lower()
    if platform == 'Douyin':
        if 'unsupported url' in low or '404' in low:
            return "Link Douyin rút gọn đã hết hạn hoặc bị chuyển về trang chủ. Hãy copy lại link mới từ Douyin."
        return ("Douyin bắt buộc cookie còn hạn. Bấm nút COOKIE → Chọn file để nạp douyin_cookies.txt "
                "(xuất bằng tiện ích Get cookies.txt trên trình duyệt đang đăng nhập Douyin), hoặc đóng hết Chrome rồi thử lại.")
    if platform == 'TikTok':
        if 'private' in low or 'login' in low:
            return "Video TikTok riêng tư hoặc yêu cầu đăng nhập. Bấm COOKIE → Chọn file để nạp tiktok_cookies.txt."
        return ("Không lấy được video TikTok qua cả yt-dlp lẫn nguồn phụ tikwm. "
                "Kiểm tra lại link hoặc thử lại sau vài phút.")
    if platform == 'Instagram':
        if 'empty media response' in low or 'login' in low or 'cookie' in low or 'dpapi' in low:
            return f"Instagram đã thử chế độ public/resolver nhưng chưa lấy được video. {instagram_missing_reason()}"
        return last_err or f"Instagram không trả về thông tin video. {instagram_missing_reason()}"
    if platform == 'Facebook':
        return ("Facebook chặn video này (riêng tư / cần đăng nhập). Bấm COOKIE → Chọn file để nạp "
                "facebook_cookies.txt, hoặc dùng link bài viết công khai.")
    if platform == 'Twitter/X':
        return ("X/Twitter yêu cầu đăng nhập cho video này. Bấm COOKIE → Chọn file để nạp twitter_cookies.txt.")
    if platform == 'YouTube' and _is_bot_challenge_error(last_err):
        return ("YouTube chặn IP này (bot-check). App đã thử android + cookie trình duyệt nhưng chưa qua được. "
                "Cách chắc ăn: bấm nút COOKIE → Chọn file để nạp youtube_cookies.txt (xuất bằng tiện ích 'Get cookies.txt' "
                "trên trình duyệt đang đăng nhập YouTube). Hoặc đóng hết Chrome rồi bấm lại, hoặc đợi 5-10 phút.")
    if platform in CN_PLATFORMS:
        slug = PLATFORM_SLUGS.get(platform, 'site')
        return f"{platform} cần cookie còn hạn. Bấm COOKIE → Chọn file để nạp {slug}_cookies.txt."
    return last_err or f"Không lấy được video từ {platform}. Kiểm tra lại link hoặc thử nạp cookie."

def is_youtube_url(url):
    return detect_platform(url) == 'YouTube'

def _is_bot_challenge_error(msg):
    low = (msg or '').lower()
    return 'sign in to confirm' in low or "you're not a bot" in low or 'not a bot' in low

def youtube_cookie_specs():
    specs = []
    seen = set()
    def add(spec):
        if spec not in seen:
            seen.add(spec)
            specs.append(spec)
    for browser in ('chrome', 'edge', 'firefox'):
        for profile in browser_profile_dirs(browser)[:4]:
            add((browser, profile))
    add(('chrome', 'Default'))
    add(('edge', 'Default'))
    return order_specs_by_availability(specs)

def running_browsers():
    """Ten cac trinh duyet dang chay (cache ngan 5 giay de nguoi dung dong Chrome la thu lai duoc ngay)."""
    return dc.running_browsers(ttl=5.0)

def order_specs_by_availability(specs):
    """Trinh duyet dang dong len truoc - file cookie cua no doc duoc ngay.
    Trinh duyet dang mo xuong cuoi - van thu, phong khi van doc duoc.
    Giu nguyen thu tu tuong doi trong tung nhom."""
    try:
        busy = running_browsers()
        free = [sp for sp in specs if sp[0] not in busy]
        locked = [sp for sp in specs if sp[0] in busy]
        return free + locked
    except Exception:
        return specs

def generic_cookie_specs(max_profiles=3):
    specs = []
    seen = set()
    def add(spec):
        if spec not in seen:
            seen.add(spec)
            specs.append(spec)
    for browser in ('chrome', 'edge'):
        for profile in browser_profile_dirs(browser)[:max_profiles]:
            add((browser, profile))
    add(('chrome', 'Default'))
    add(('edge', 'Default'))
    add(('firefox',))
    return order_specs_by_availability(specs)

def cookie_specs_for(platform):
    if platform == 'YouTube':
        return youtube_cookie_specs()
    if platform == 'Douyin':
        return douyin_cookie_specs()
    if platform == 'Instagram':
        return instagram_cookie_specs()
    return generic_cookie_specs()

def download_attempts_for(url, allow_browser_cookies=True):
    """Chuoi nguon tai thu lan luot: chat luong cao mac dinh (JS runtime) -> du phong client/API -> file cookie -> cookie trinh duyet."""
    platform = detect_platform(url)
    attempts = []
    if platform == 'YouTube':
        # Thu mac dinh truoc (co JS runtime deno/node/quickjs) de lay dung 4K/2K/1080p/MP3
        attempts.append(('mặc định (chất lượng cao)', {}))
        attempts.append(('youtube android_vr', {'extractor_args': {'youtube': {'player_client': ['android_vr']}}, '_yt_fallback_prog': True}))
        attempts.append(('youtube android', {'extractor_args': {'youtube': {'player_client': ['android']}}, '_yt_fallback_prog': True}))
    else:
        attempts.append(('không cookie', {}))
        if platform == 'TikTok':
            attempts.append(('tiktok mobile api', {'extractor_args': {'tiktok': {'app_info': ['7355728856979392262']}}}))
            attempts.append(('nguồn phụ tikwm', {'_fallback_source': 'tikwm'}))

    for path in platform_cookie_files(platform):
        extra = {'cookiefile': path}
        if platform == 'YouTube':
            extra['extractor_args'] = {'youtube': {'player_client': ['web']}}
        attempts.append((f"cookie file {os.path.basename(path)}", extra))

    if allow_browser_cookies and platform in COOKIE_PLATFORMS:
        for spec in cookie_specs_for(platform):
            label = f"cookie {spec[0]}" + (f" {spec[1]}" if len(spec) > 1 else "")
            extra = {'cookiesfrombrowser': spec}
            if platform == 'YouTube':
                extra['extractor_args'] = {'youtube': {'player_client': ['web']}}
            attempts.append((label, extra))
    return attempts

def entry_to_url(entry):
    if not entry:
        return ''
    url = entry.get('webpage_url') or entry.get('original_url') or entry.get('url') or ''
    if url.startswith('http'):
        return url
    ie_key = str(entry.get('ie_key') or entry.get('extractor_key') or '').lower()
    if url and 'youtube' in ie_key:
        return f"https://www.youtube.com/watch?v={url}"
    return url

# Link kênh / tab Shorts / playlist dán vào ô tải video lẻ: trước đây app coi cả kênh là 1 video,
# các video ghi chồng cùng 1 file tạm nên hỏng, rồi rơi xuống thử cookie Chrome (Chrome đang mở
# thì bị khóa) và chỉ báo "Could not copy Chrome cookie database". Bung thành từng link video trước.
_LIST_URL_RE = re.compile(
    r'youtube\.com/(@[^/?#]+|channel/[^/?#]+|c/[^/?#]+|user/[^/?#]+)(/(shorts|videos|streams|featured))?/?([?#].*)?$'
    r'|youtube\.com/playlist\?'
    r'|tiktok\.com/@[^/?#]+/?([?#].*)?$', re.I)

SINGLE_LIST_LIMIT = 10

def is_list_url(url):
    return bool(_LIST_URL_RE.search(url or ''))

def expand_list_url(url, limit=None):
    platform = detect_platform(url)
    base_extra = {'extract_flat': True, 'skip_download': True, 'socket_timeout': 30, 'noplaylist': False}
    if limit:
        base_extra['playlistend'] = limit
    candidates = [{}]
    for path in platform_cookie_files(platform):
        candidates.append({'cookiefile': path})
    for spec in cookie_specs_for(platform)[:3]:
        candidates.append({'cookiesfrombrowser': spec})
    last_err = None
    info = None
    for cand in candidates:
        opts = dc.common_ytdlp_opts(platform=platform, extra={**base_extra, **cand})
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
            if info:
                break
        except Exception as e:
            last_err = e
            if cand and is_cookie_error(str(e)):
                continue
            if not cand and not (_is_bot_challenge_error(str(e)) or 'login' in str(e).lower()):
                raise
    if not info and last_err:
        raise last_err
    out = []
    for e in (info or {}).get('entries') or []:
        u = entry_to_url(e)
        if u and u not in out:
            out.append(u)
    return out

def is_cookie_error(msg):
    low = (msg or '').lower()
    return any(k in low for k in ('dpapi', 'could not copy', 'cookie database',
                                   'failed to decrypt', 'unsupported platform'))

def start_pin_bridge_thread():
    """Mở app là có luôn cầu nối 127.0.0.1 (cổng 8765, bận thì 8766, 8767) cho tiện ích Pinterest AutoPost (Nuôi Pin).
    Cổng đã có cầu nối thật chạy thì thôi, không báo lỗi."""
    try:
        import pin_bridge
        server, _port = pin_bridge.khoi_dong_bridge(log=lambda *_a: None)
    except Exception:
        return None
    if server is None:
        return None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server

def download_binary(url, path, referer=None):
    dc.download_binary(url, path, referer=referer, timeout=45)

class VideoDownloaderApp(ctk.CTk):
    FONT = "Helvetica Neue"
    def __init__(self):
        super().__init__()
        self.title("⚡ Pro Video Downloader | ducpt.com")
        self.geometry("540x880")
        self.resizable(False, False)
        # Set window icon for titlebar + taskbar
        try:
            icon_path = resource_path("icon.ico")
            if os.path.exists(icon_path):
                self.iconbitmap(icon_path)
        except:
            try:
                # Fallback for some Windows versions
                self.wm_iconbitmap(icon_path)
            except: pass
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        cfg = load_config()
        saved_path = cfg.get('download_path', DOWNLOAD_PATH)
        self.download_path = saved_path if os.path.isdir(saved_path) else DOWNLOAD_PATH
        self.auto_browser_cookies_ok = bool(cfg.get('auto_browser_cookies_ok'))
        self.history = load_history()
        self._last_hook_time = 0
        self._donate_imgs = None
        self._qr_visible = False
        self._global_stats = None
        self._last_clipboard_text = ""
        self._last_clipboard_url = ""
        self._toasts = []
        self._notif_open = False
        self._active_now = None
        self._busy = False   # dang co job tai chay -> khoa moi nut tai
        self._notif_hist = load_notif_history()
        self.configure(fg_color=SK_WIN)
        self.setup_ui()
        self._watch_clipboard()
        # Start user counter in background (non-blocking)
        threading.Thread(target=self._register_and_fetch_count, daemon=True).start()
        # Check for updates in background
        threading.Thread(target=self._check_for_updates, daemon=True).start()
        # Background self-healing: update yt-dlp core & bootstrap FFmpeg on clean PCs
        dc.check_and_update_ytdlp_async(on_updated=self._on_ytdlp_updated)
        dc.ensure_ffmpeg_async(on_ready=self._on_ffmpeg_ready)

    def _on_ytdlp_updated(self, new_ver):
        self.after(0, lambda v=new_ver: self._show_toast(
            f"Đã cập nhật lõi tải yt-dlp {v}",
            "Bản mới sẽ tự kích hoạt từ lần mở app tiếp theo.",
            kind="success", ttl=7000
        ))

    def _on_ffmpeg_ready(self, _path):
        global HAS_FFMPEG, FORMAT_MAP
        HAS_FFMPEG = True
        FORMAT_MAP = _FMT_FFMPEG
        self.after(0, lambda: self._show_toast(
            "Đã tự động cài FFmpeg",
            "Hỗ trợ tải 1080p, 2K, 4K và MP3 chất lượng cao.",
            kind="success", ttl=7000
        ))

    def setup_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)  # tabview expands (Row 3)

        # === RIBBON THONG BAO (row 0, an mac dinh) ===
        self._build_ribbon()

        # === HEADER LOGO & TITLE ===
        header_frame = ctk.CTkFrame(self, fg_color=SK_PANEL, corner_radius=0)
        header_frame.grid(row=1, column=0, sticky="ew", padx=0, pady=0)
        
        # Stylized Canvas Logo (Compact)
        self._build_header_logo(header_frame)
        
        title_subframe = ctk.CTkFrame(header_frame, fg_color="transparent")
        title_subframe.pack(side="left", pady=6)
        
        ctk.CTkLabel(title_subframe, text="PRO VIDEO DOWNLOADER",
                     font=ctk.CTkFont(family=self.FONT, size=16, weight="bold"),
                     text_color="#00e0b0").pack(anchor="w")
        ctk.CTkLabel(title_subframe, text="ULTIMATE TURBO v" + APP_VERSION,
                     font=ctk.CTkFont(family=self.FONT, size=9),
                     text_color=SK_DIM).pack(anchor="w")

        # --- Chuong thong bao (ben phai header) ---
        self.bell_btn = ctk.CTkButton(
            header_frame, text="\U0001F514", width=34, height=34, corner_radius=17,
            fg_color=SK_PANEL, hover_color=SK_CARD, text_color=SK_GOLD,
            font=ctk.CTkFont(family="Segoe UI Emoji", size=15),
            command=self._toggle_notif_panel)
        self.bell_btn.pack(side="right", padx=(2, 12))

        # --- Pill trang thai may chu ---
        self.online_pill = ctk.CTkLabel(
            header_frame, text="\u25CF  \u0111ang k\u1ebft n\u1ed1i", corner_radius=11,
            fg_color="#0d3b30", text_color="#6fe8c0", height=22,
            font=ctk.CTkFont(family=self.FONT, size=10, weight="bold"))
        self.online_pill.pack(side="right", padx=(0, 6), ipadx=9)

        # === MARQUEE (row 1) ===
        self.marquee_canvas = tk.Canvas(self, bg=SK_PANEL, highlightthickness=0, height=22)
        self.marquee_canvas.grid(row=2, column=0, sticky="ew", padx=0, pady=0)
        self._marquee_x = 540
        self._marquee_str = "✨ Chào mừng bạn đến với Pro Video Downloader!  ❤️  Hỗ trợ tải video & tự động hoá Pinterest tại ducpt.com/autopin     •     "
        self._animate_marquee()

        self.tabview = ctk.CTkTabview(self, corner_radius=16, fg_color=SK_PANEL,
                                     segmented_button_fg_color=SK_PANEL,
                                     segmented_button_selected_color="#0f8f72",
                                     segmented_button_selected_hover_color="#0c7a61",
                                     segmented_button_unselected_color=SK_PANEL,
                                     segmented_button_unselected_hover_color=SK_CARD,
                                     text_color="#dfe6f2")
        self.tabview.grid(row=3, column=0, padx=16, pady=(8, 8), sticky="nsew")
        self.tabview.add("▶ Tải Video")
        self.tabview.add("⏬ Hàng Loạt")
        self.tabview.add("📡 Quét Kênh")
        self.tabview.add("🖼 Thumbnail")
        self.tabview.add("🕓 Lịch Sử")
        self.tabview._segmented_button.configure(
            font=ctk.CTkFont(family=self.FONT, size=12, weight="bold"))
        self.tabview.configure(command=self._style_tabs)
        self.after(60, self._style_tabs)

        # === TAB 1: SINGLE ===
        t1 = self.tabview.tab("▶ Tải Video")
        t1.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(t1, text=f"Hỗ trợ: {PLATFORMS}", font=ctk.CTkFont(family=self.FONT, size=10),
            text_color="#666", wraplength=460).pack(pady=(12, 4))
        
        uf = ctk.CTkFrame(t1, fg_color="transparent"); uf.pack(pady=(10, 10), fill="x", padx=20)
        self.single_url = ctk.CTkEntry(uf, placeholder_text="Dán link video tại đây...", height=50,
            font=ctk.CTkFont(family=self.FONT, size=14), corner_radius=10)
        self.single_url.pack(side="left", fill="x", expand=True, padx=(0, 10))
        ctk.CTkButton(uf, text="📋", width=50, height=50, command=lambda: self._paste_to(self.single_url),
            font=ctk.CTkFont(size=20), fg_color="#444", hover_color="#555", corner_radius=10).pack(side="right")
        
        qf = ctk.CTkFrame(t1, fg_color="transparent"); qf.pack(pady=(5, 15))
        ctk.CTkLabel(qf, text="Chất lượng:", font=ctk.CTkFont(family=self.FONT, size=13)).pack(side="left", padx=(0, 10))
        self.q_menu = ctk.CTkOptionMenu(qf, width=220, height=36, values=list(FORMAT_MAP.keys()), corner_radius=8, fg_color="#2c3e50")
        self.q_menu.pack(side="left")
        
        self.btn_single = ctk.CTkButton(t1, text="⚡  BẮT ĐẦU TẢI NGAY", command=self.on_single, width=280, height=54,
            font=ctk.CTkFont(family=self.FONT, size=16, weight="bold"), fg_color="#00b894", hover_color="#00a381", corner_radius=12)
        self.btn_single.pack(pady=(10, 10))

        # === TAB 2: BULK ===
        t2 = self.tabview.tab("⏬ Hàng Loạt")
        t2.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(t2, text="Dán danh sách link (mỗi dòng 1 link)",
            font=ctk.CTkFont(family=self.FONT, size=14, weight="bold")).pack(pady=(10, 6))
        self.bulk_text = ctk.CTkTextbox(t2, width=480, height=110,
            font=ctk.CTkFont(family=self.FONT, size=12), corner_radius=10, border_width=1, border_color="#34495e")
        self.bulk_text.pack(pady=(0, 8), padx=20)
        self.q_bulk = ctk.CTkOptionMenu(t2, width=220, height=36, values=list(FORMAT_MAP.keys()), corner_radius=8, fg_color="#2c3e50")
        self.q_bulk.pack(pady=(0, 8))
        self.btn_bulk = ctk.CTkButton(t2, text="⚡  BẮT ĐẦU TẢI NGAY", command=self.on_bulk, width=320, height=52,
            font=ctk.CTkFont(family=self.FONT, size=16, weight="bold"), fg_color="#00b894", hover_color="#00a381", corner_radius=12)
        self.btn_bulk.pack(pady=(4, 8))

        # === TAB 3: CHANNEL SCAN ===
        t3 = self.tabview.tab("📡 Quét Kênh")
        t3.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(t3, text="Hỗ trợ: Quét Video từ Kênh/Playlist", font=ctk.CTkFont(family=self.FONT, size=10),
            text_color="#666", wraplength=460).pack(pady=(12, 10))
        
        self.chan_url = ctk.CTkEntry(t3, placeholder_text="Dán URL kênh/playlist YouTube, TikTok, Douyin...",
            width=480, height=50, font=ctk.CTkFont(family=self.FONT, size=14), corner_radius=10)
        self.chan_url.pack(pady=(0, 15), padx=20)
        
        self.q_chan = ctk.CTkOptionMenu(t3, width=220, height=36, values=list(FORMAT_MAP.keys()), corner_radius=8, fg_color="#2c3e50")
        self.q_chan.pack(pady=(0, 15))
        
        cf = ctk.CTkFrame(t3, fg_color="transparent"); cf.pack(pady=(0, 15))
        ctk.CTkLabel(cf, text="Số lượng:", font=ctk.CTkFont(family=self.FONT, size=13)).pack(side="left", padx=(0, 8))
        self.chan_limit = ctk.CTkOptionMenu(cf, width=140, height=32, values=["Tất cả", "10 video", "20 video", "50 video", "100 video"], corner_radius=8)
        self.chan_limit.pack(side="left")
        bf = ctk.CTkFrame(t3, fg_color="transparent"); bf.pack(pady=(0, 10))
        self.btn_scan = ctk.CTkButton(bf, text="🔍 QUÉT KÊNH", command=self.on_scan, width=160, height=46,
            font=ctk.CTkFont(family=self.FONT, size=13, weight="bold"), fg_color="#6c5ce7", hover_color="#5a4bd1", corner_radius=10)
        self.btn_scan.pack(side="left", padx=8)
        self.btn_chan_dl = ctk.CTkButton(bf, text="⏬ TẢI TẤT CẢ", command=self.on_chan_download, width=160, height=46,
            font=ctk.CTkFont(family=self.FONT, size=13, weight="bold"), fg_color="#00b894", hover_color="#00a381", state="disabled", corner_radius=10)
        self.btn_chan_dl.pack(side="left", padx=8)
        self.chan_info = ctk.CTkLabel(t3, text="", font=ctk.CTkFont(family=self.FONT, size=11), text_color="#8cf", wraplength=460)
        self.chan_info.pack(pady=(4, 4))
        self.chan_list = ctk.CTkTextbox(t3, width=480, height=110, state="disabled",
            font=ctk.CTkFont(family=self.FONT, size=11))
        self.chan_list.pack(pady=(0, 6), padx=12)
        self._chan_videos = []

        # === TAB 4: THUMBNAIL ===
        t4 = self.tabview.tab("🖼 Thumbnail")
        t4.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(t4, text="Hỗ trợ: Tải ảnh bìa chất lượng cao", font=ctk.CTkFont(family=self.FONT, size=10),
            text_color="#666", wraplength=460).pack(pady=(12, 10))
            
        self.thumb_url = ctk.CTkEntry(t4, placeholder_text="Dán link video muốn lấy ảnh...",
            width=480, height=50, font=ctk.CTkFont(family=self.FONT, size=14), corner_radius=10)
        self.thumb_url.pack(pady=(0, 15), padx=20)
        
        self.btn_thumb = ctk.CTkButton(t4, text="🖼  TẢI THUMBNAIL LẺ", command=self.on_thumb, width=260, height=50,
            font=ctk.CTkFont(family=self.FONT, size=15, weight="bold"), fg_color="#6c5ce7", hover_color="#5a4bd1", corner_radius=10)
        self.btn_thumb.pack(pady=(0, 15))
        
        self.thumb_info = ctk.CTkLabel(t4, text="", font=ctk.CTkFont(family=self.FONT, size=11),
            text_color="#8cf", wraplength=460)
        self.thumb_info.pack(pady=(0, 10))
        
        self.thumb_bulk = ctk.CTkTextbox(t4, width=480, height=100,
            font=ctk.CTkFont(family=self.FONT, size=12), corner_radius=10, border_width=1, border_color="#34495e")
        self.thumb_bulk.pack(pady=(0, 15), padx=20)
        
        self.btn_thumb_bulk = ctk.CTkButton(t4, text="🖼  TẢI HÀNG LOẠT THUMBNAIL", command=self.on_thumb_bulk,
            width=260, height=46, font=ctk.CTkFont(family=self.FONT, size=13, weight="bold"),
            fg_color="#6c5ce7", hover_color="#5a4bd1", corner_radius=10)
        self.btn_thumb_bulk.pack(pady=(0, 10))

        # === TAB 5: HISTORY ===
        t5 = self.tabview.tab("🕓 Lịch Sử")
        t5.grid_columnconfigure(0, weight=1)
        hh = ctk.CTkFrame(t5, fg_color="transparent"); hh.pack(fill="x", pady=(12, 8), padx=12)
        self.hist_count = ctk.CTkLabel(hh, text=f"📊 Đã tải: {len(self.history)} video",
            font=ctk.CTkFont(family=self.FONT, size=14, weight="bold"))
        self.hist_count.pack(side="left")
        ctk.CTkButton(hh, text="🗑 Xóa", width=76, height=32, fg_color="#e74c3c", hover_color="#c0392b",
            font=ctk.CTkFont(family=self.FONT, size=12), command=self.clear_history).pack(side="right")
        self.hist_text = ctk.CTkTextbox(t5, width=480, height=310, state="disabled",
            font=ctk.CTkFont(family=self.FONT, size=12))
        self.hist_text.pack(pady=(0, 8), padx=12)
        self._refresh_hist()

        # === USER CHART (bar chart) ===
        chart_frame = ctk.CTkFrame(self, fg_color=SK_PANEL, corner_radius=13, height=120)
        chart_frame.grid(row=4, column=0, padx=16, pady=(0, 4), sticky="ew")
        chart_frame.grid_propagate(False)
        chart_frame.grid_columnconfigure(0, weight=1)
        
        # Thêm Label tổng lượt sử dụng (Nổi bật)
        self.total_lbl = ctk.CTkLabel(chart_frame, text=f"📊 {get_usage_total_floor():,} Lượt sử dụng app của Đức",
            font=ctk.CTkFont(family="Segoe UI Emoji", size=14, weight="bold"), text_color="#6fe8c0")
        self.total_lbl.pack(pady=(6, 0))

        self.chart_canvas = tk.Canvas(chart_frame, bg=SK_PANEL, highlightthickness=0, height=75)
        self.chart_canvas.pack(fill="both", expand=True, padx=6, pady=(0, 4))
        self._chart_data = []
        self._chart_total = get_usage_total_floor()
        self.chart_canvas.bind("<Configure>", lambda e: self._draw_chart(1.0) if self._chart_data else None)

        # === STATUS BAR ===
        sf = ctk.CTkFrame(self, fg_color="transparent")
        sf.grid(row=5, column=0, padx=16, pady=(0, 6), sticky="ew"); sf.grid_columnconfigure(0, weight=1)
        self.pbar = ctk.CTkProgressBar(sf, width=490); self.pbar.set(0)
        self.pbar.grid(row=0, column=0, pady=(6, 2)); self.pbar.grid_remove()
        self.status = ctk.CTkLabel(sf, text="Sẵn sàng", font=ctk.CTkFont(family=self.FONT, size=13))
        self.status.grid(row=1, column=0, pady=(2, 6))
        fbf = ctk.CTkFrame(sf, fg_color="transparent"); fbf.grid(row=2, column=0, pady=(0, 4))
        ctk.CTkButton(fbf, text="📂  MỞ THƯ MỤC", command=self._open_download_folder,
            fg_color="#2ecc71", hover_color="#27ae60", width=150, height=38,
            font=ctk.CTkFont(family=self.FONT, size=13, weight="bold")).pack(side="left", padx=(0, 10))
        ctk.CTkButton(fbf, text="📁  ĐỔI THƯ MỤC", command=self._pick_folder,
            fg_color="#636e72", hover_color="#2d3436", width=150, height=38,
            font=ctk.CTkFont(family=self.FONT, size=13, weight="bold")).pack(side="left", padx=(0, 10))
        ctk.CTkButton(fbf, text="🍪 COOKIE", command=self._import_cookie_file,
            fg_color="#e17055", hover_color="#d35400", width=120, height=38,
            font=ctk.CTkFont(family=self.FONT, size=12, weight="bold")).pack(side="left")
        self.path_label = ctk.CTkLabel(sf, text=f"📍 {self.download_path}",
            font=ctk.CTkFont(family=self.FONT, size=10), text_color="#777", wraplength=490)
        self.path_label.grid(row=3, column=0, pady=(0, 4))

        # === COFFEE FOOTER with hover QR ===
        self._build_coffee_footer()
        for _r in (0, 1, 2, 4, 5, 6):
            self.grid_rowconfigure(_r, weight=0)

    def _build_header_logo(self, parent):
        """Header dung dung icon.ico - cung mot logo voi titlebar va taskbar.
        Neu khong doc duoc file thi ve tay nhu ban cu de khong bao gio trong."""
        try:
            ico = resource_path("icon.ico")
            img = Image.open(ico)
            try:
                img.size = (256, 256)   # lay frame net nhat trong file .ico
            except Exception:
                pass
            img = img.convert("RGBA")
            self._logo_img = ctk.CTkImage(light_image=img, dark_image=img, size=(38, 38))
            self.logo_lbl = ctk.CTkLabel(parent, image=self._logo_img, text="")
            self.logo_lbl.pack(side="left", padx=(14, 8), pady=6)
            return
        except Exception:
            pass
        self.logo_canvas = tk.Canvas(parent, bg=SK_PANEL, highlightthickness=0,
                                     width=40, height=40)
        self.logo_canvas.pack(side="left", padx=(14, 8), pady=6)
        self.logo_canvas.create_oval(2, 2, 38, 38, outline=SK_ACCENT, width=2)
        self.logo_canvas.create_oval(6, 6, 34, 34, outline="#55efc4", width=1)
        self.logo_canvas.create_text(20, 20, text="\u26a1", fill="#f1c40f",
                                     font=(self.FONT, 22, "bold"))

    def _style_tabs(self):
        """Tab dang chon: nen mint, chu toi. Tab con lai: nen panel, chu sang.
        Dung API noi bo cua CTkSegmentedButton nen boc try - hong thi giu mau tinh."""
        try:
            cur = self.tabview.get()
            for name, btn in self.tabview._segmented_button._buttons_dict.items():
                if name == cur:
                    btn.configure(fg_color=SK_ACCENT, hover_color=SK_ACC_HOV,
                                  text_color=SK_ACC_INK)
                else:
                    btn.configure(fg_color=SK_PANEL, hover_color=SK_CARD,
                                  text_color="#8f97b3")
        except Exception:
            pass

    # ===================================================================
    # HE THONG BAO TOAN SERVER (1.9.16)
    # Nguon: khoi "announcement" trong JSON cua COUNTER_API_URL.
    # kind = critical -> dai bang | success/warning -> toast | info -> chi vao chuong
    # ===================================================================

    KIND_STYLE = {
        'critical': ("#e0685c", "#2d0c08", "\u26A0"),
        'warning':  ("#f0c070", "#2e2308", "\u26A0"),
        'success':  (SK_ACCENT, SK_ACC_INK, "\u2726"),
        'info':     ("#4f9dd6", "#07223a", "\u2139"),
    }

    def _kind_style(self, kind):
        return self.KIND_STYLE.get(kind, self.KIND_STYLE['info'])

    # ---------- DAI BANG (row 0) ----------
    def _build_ribbon(self):
        self.ribbon = ctk.CTkFrame(self, fg_color=SK_ACCENT, corner_radius=0, height=38)
        self.ribbon.grid(row=0, column=0, sticky="ew")
        self.ribbon.grid_propagate(False)
        self.ribbon.grid_columnconfigure(1, weight=1)

        self.ribbon_icon = ctk.CTkLabel(self.ribbon, text="\u2726", width=22,
            font=ctk.CTkFont(family="Segoe UI Symbol", size=14, weight="bold"),
            text_color=SK_ACC_INK)
        self.ribbon_icon.grid(row=0, column=0, padx=(12, 4), pady=8)

        self.ribbon_lbl = ctk.CTkLabel(self.ribbon, text="", anchor="w",
            font=ctk.CTkFont(family=self.FONT, size=12, weight="bold"),
            text_color=SK_ACC_INK)
        self.ribbon_lbl.grid(row=0, column=1, sticky="ew", pady=8)

        self.ribbon_cta = ctk.CTkButton(self.ribbon, text="", width=86, height=24,
            corner_radius=6, fg_color=SK_ACC_INK, hover_color="#0a4034",
            text_color="#7defc9",
            font=ctk.CTkFont(family=self.FONT, size=11, weight="bold"),
            command=lambda: None)
        self.ribbon_cta.grid(row=0, column=2, padx=(6, 4), pady=8)
        self.ribbon_cta.grid_remove()

        ctk.CTkButton(self.ribbon, text="\u2715", width=24, height=24, corner_radius=6,
            fg_color="transparent", hover_color="#00a888", text_color=SK_ACC_INK,
            font=ctk.CTkFont(family=self.FONT, size=13, weight="bold"),
            command=self._hide_ribbon).grid(row=0, column=3, padx=(0, 8), pady=8)

        self.ribbon.grid_remove()
        self._ribbon_job = None

    def _show_ribbon(self, text, kind="success", cta_text="", cta_url="", hold_ms=0):
        """hold_ms=0 -> dai bang o lai cho toi khi nguoi dung bam X."""
        try:
            bg, ink, icon = self._kind_style(kind)
            self.ribbon.configure(fg_color=bg)
            self.ribbon_icon.configure(text=icon, text_color=ink)
            self.ribbon_lbl.configure(text=text, text_color=ink)
            if cta_text and cta_url:
                self.ribbon_cta.configure(
                    text=cta_text, fg_color=ink,
                    command=lambda u=cta_url: webbrowser.open(u))
                self.ribbon_cta.grid()
            else:
                self.ribbon_cta.grid_remove()
            self.ribbon.grid()
            if self._ribbon_job:
                try: self.after_cancel(self._ribbon_job)
                except Exception: pass
                self._ribbon_job = None
            if hold_ms:
                self._ribbon_job = self.after(hold_ms, self._hide_ribbon)
        except Exception:
            pass

    def _hide_ribbon(self):
        try:
            self.ribbon.grid_remove()
            if self._ribbon_job:
                try: self.after_cancel(self._ribbon_job)
                except Exception: pass
                self._ribbon_job = None
        except Exception:
            pass

    # ---------- TOAST GOC DUOI PHAI ----------
    def _show_toast(self, title, sub="", kind="success", cta_text="", cta_url="",
                    cta2_text="", cta2_url="", ttl=8000):
        try:
            accent, _ink, _icon = self._kind_style(kind)
            card = ctk.CTkFrame(self, fg_color=SK_CARD, corner_radius=9,
                                border_width=0, width=286)

            bar = ctk.CTkFrame(card, fg_color=accent, corner_radius=2, width=3)
            bar.pack(side="left", fill="y", padx=(3, 0), pady=3)

            body = ctk.CTkFrame(card, fg_color="transparent")
            body.pack(side="left", fill="both", expand=True, padx=(9, 8), pady=8)

            ctk.CTkLabel(body, text=title, anchor="w", justify="left", wraplength=250,
                font=ctk.CTkFont(family=self.FONT, size=12, weight="bold"),
                text_color=accent).pack(anchor="w")
            if sub:
                ctk.CTkLabel(body, text=sub, anchor="w", justify="left", wraplength=250,
                    font=ctk.CTkFont(family=self.FONT, size=10),
                    text_color="#9aa2bd").pack(anchor="w", pady=(1, 0))

            links = [(cta_text, cta_url), (cta2_text, cta2_url)]
            links = [(t, u) for t, u in links if t and u]
            if links:
                lf = ctk.CTkFrame(body, fg_color="transparent")
                lf.pack(anchor="w", pady=(7, 0))
                for t, u in links:
                    ctk.CTkButton(lf, text=t, width=0, height=23, corner_radius=6,
                        fg_color=SK_SLATE, hover_color="#333a5c", text_color="#cfd4e6",
                        font=ctk.CTkFont(family=self.FONT, size=10, weight="bold"),
                        command=lambda url=u: webbrowser.open(url)
                    ).pack(side="left", padx=(0, 6), ipadx=7)

            ctk.CTkButton(card, text="\u2715", width=20, height=20, corner_radius=5,
                fg_color="transparent", hover_color=SK_SLATE, text_color=SK_DIM,
                font=ctk.CTkFont(family=self.FONT, size=11),
                command=lambda c=card: self._kill_toast(c)
            ).pack(side="right", anchor="n", padx=(0, 6), pady=6)

            self._toasts.append(card)
            self._layout_toasts()
            if ttl:
                self.after(ttl, lambda c=card: self._kill_toast(c))
            return card
        except Exception:
            return None

    def _layout_toasts(self):
        """Xep chong tu duoi len, giu toi da 3 cai."""
        try:
            while len(self._toasts) > 3:
                self._kill_toast(self._toasts[0])
            self.update_idletasks()
            y = -14
            for card in reversed(self._toasts):
                card.place(relx=1.0, rely=1.0, anchor="se", x=-16, y=y)
                h = card.winfo_reqheight() or 56
                y -= (h + 8)
        except Exception:
            pass

    def _kill_toast(self, card):
        try:
            if card in self._toasts:
                self._toasts.remove(card)
            card.place_forget()
            card.destroy()
            self._layout_toasts()
        except Exception:
            pass

    # ---------- BANG CHUONG ----------
    def _toggle_notif_panel(self):
        if self._notif_open:
            self._close_notif_panel()
        else:
            self._open_notif_panel()

    def _open_notif_panel(self):
        try:
            self._close_notif_panel()
            self._notif_hist = load_notif_history()
            p = ctk.CTkFrame(self, fg_color=SK_CARD, corner_radius=10,
                             border_width=1, border_color=SK_BORDER, width=252)
            head = ctk.CTkFrame(p, fg_color="transparent")
            head.pack(fill="x", padx=11, pady=(9, 4))
            ctk.CTkLabel(head, text="Th\u00f4ng b\u00e1o", anchor="w",
                font=ctk.CTkFont(family=self.FONT, size=12, weight="bold"),
                text_color="#cfd4e6").pack(side="left")
            ctk.CTkButton(head, text="\u2715", width=20, height=20, corner_radius=5,
                fg_color="transparent", hover_color=SK_SLATE, text_color=SK_DIM,
                font=ctk.CTkFont(family=self.FONT, size=11),
                command=self._close_notif_panel).pack(side="right")

            if not self._notif_hist:
                ctk.CTkLabel(p, text="Ch\u01b0a c\u00f3 th\u00f4ng b\u00e1o n\u00e0o",
                    font=ctk.CTkFont(family=self.FONT, size=11),
                    text_color=SK_FAINT).pack(padx=11, pady=(6, 14))
            else:
                for it in self._notif_hist[:6]:
                    row = ctk.CTkFrame(p, fg_color="transparent", height=1)
                    row.pack(fill="x", padx=11, pady=0)
                    ctk.CTkFrame(row, fg_color="#262c44", height=1).pack(fill="x")
                    ctk.CTkLabel(p, text=it.get('title') or '', anchor="w", justify="left",
                        wraplength=224,
                        font=ctk.CTkFont(family=self.FONT, size=12),
                        text_color=SK_TXT).pack(anchor="w", fill="x", padx=11, pady=(7, 0))
                    ctk.CTkLabel(p, text=it.get('time') or '', anchor="w",
                        font=ctk.CTkFont(family=self.FONT, size=10),
                        text_color=SK_FAINT).pack(anchor="w", fill="x", padx=11, pady=(0, 7))
                ctk.CTkFrame(p, fg_color="transparent", height=4).pack()

            self.update_idletasks()
            y = self.bell_btn.winfo_rooty() - self.winfo_rooty() + 38
            p.place(relx=1.0, y=y, anchor="ne", x=-12)
            self._notif_panel = p
            self._notif_open = True
            self._mark_notif_read()
        except Exception:
            self._notif_open = False

    def _close_notif_panel(self):
        try:
            if getattr(self, '_notif_panel', None):
                self._notif_panel.place_forget()
                self._notif_panel.destroy()
                self._notif_panel = None
        except Exception:
            pass
        self._notif_open = False

    def _mark_notif_unread(self):
        try:
            self.bell_btn.configure(text_color="#ff5a52")
        except Exception:
            pass

    def _mark_notif_read(self):
        try:
            self.bell_btn.configure(text_color=SK_GOLD)
        except Exception:
            pass

    # ---------- PILL TRANG THAI MAY CHU ----------
    def _set_online(self, n):
        """n = so may dang mo app; None = API khong tra so nay; -1 = mat mang."""
        try:
            if n is None:
                self.online_pill.configure(
                    text="\u25CF  online", fg_color="#0d3b30", text_color="#6fe8c0")
            elif n < 0:
                self.online_pill.configure(
                    text="\u25CF  offline", fg_color="#2e2430", text_color="#9a8a96")
            else:
                self.online_pill.configure(
                    text="\u25CF  %d online" % n, fg_color="#0d3b30", text_color="#6fe8c0")
        except Exception:
            pass

    # ---------- DIEU PHOI TIN ----------
    def _handle_announcement(self, ann):
        """Chay tren luong chinh. Moi id chi bung popup mot lan tren moi may."""
        try:
            if not ann:
                return
            already_seen = (get_seen_announcement() == ann['id'])
            push_notif_history(ann)
            self._notif_hist = load_notif_history()
            if already_seen:
                return
            remember_announcement(ann['id'])
            self._mark_notif_unread()

            kind = ann.get('kind', 'info')
            title = ann.get('title') or ''
            msg = ann.get('message') or ''

            if kind == 'critical':
                self._show_ribbon(title or msg, kind='critical',
                                  cta_text=ann.get('cta_text', ''),
                                  cta_url=ann.get('cta_url', ''), hold_ms=0)
            elif kind in ('success', 'warning'):
                self._show_ribbon(title, kind=kind,
                                  cta_text=ann.get('cta_text', ''),
                                  cta_url=ann.get('cta_url', ''), hold_ms=12000)
                self._show_toast(title, msg, kind=kind,
                                 cta_text=ann.get('cta_text', ''),
                                 cta_url=ann.get('cta_url', ''),
                                 cta2_text=ann.get('cta2_text', ''),
                                 cta2_url=ann.get('cta2_url', ''))
            # kind == info: chi nam trong bang chuong, khong bung gi
        except Exception:
            pass

    def _apply_api_extras(self, stats):
        """Goi tu luong nen: doc active_now + announcement roi day len luong chinh."""
        try:
            if not isinstance(stats, dict):
                self.after(0, lambda: self._set_online(-1))
                return
            n = get_active_now(stats)
            self.after(0, lambda v=n: self._set_online(v))
            ann = normalize_announcement(stats)
            if ann:
                self.after(0, lambda a=ann: self._handle_announcement(a))
        except Exception:
            pass

    # ===== MARQUEE =====
    def _animate_marquee(self):
        """Scroll thank-you text from right to left."""
        c = self.marquee_canvas
        c.delete("all")
        w = c.winfo_width()
        if w < 10:
            w = 540
        c.create_text(self._marquee_x, 11, text=self._marquee_str,
                      fill=SK_GOLD, font=(self.FONT, 10), anchor="w")
        text_id = c.create_text(0, -100, text=self._marquee_str,
                                font=(self.FONT, 10), anchor="w")
        bbox = c.bbox(text_id)
        text_w = (bbox[2] - bbox[0]) if bbox else 400
        c.delete(text_id)
        self._marquee_x -= 1.5
        if self._marquee_x < -text_w:
            self._marquee_x = w
        self.after(30, self._animate_marquee)

    # ===== APP DIALOGS =====
    def _show_dialog(self, title, message, kind="info", buttons=("OK",)):
        result = {"value": buttons[0] if buttons else "OK"}
        colors = {
            "info": ("#3498db", "#2980b9"),
            "success": ("#2ecc71", "#27ae60"),
            "warning": ("#f39c12", "#d68910"),
            "error": ("#e74c3c", "#c0392b"),
        }
        accent, hover = colors.get(kind, colors["info"])

        dlg = ctk.CTkToplevel(self)
        dlg.title(title)
        dlg.geometry("420x230")
        dlg.resizable(False, False)
        dlg.configure(fg_color="#141422")
        dlg.transient(self)
        dlg.grab_set()

        try:
            dlg.attributes("-topmost", True)
            dlg.after(200, lambda: dlg.attributes("-topmost", False))
        except:
            pass

        wrap = ctk.CTkFrame(dlg, fg_color="#1a1a2e", corner_radius=12)
        wrap.pack(fill="both", expand=True, padx=14, pady=14)

        ctk.CTkLabel(
            wrap,
            text=title,
            font=ctk.CTkFont(family=self.FONT, size=17, weight="bold"),
            text_color=accent,
        ).pack(anchor="w", padx=18, pady=(16, 8))

        ctk.CTkLabel(
            wrap,
            text=message,
            font=ctk.CTkFont(family=self.FONT, size=13),
            text_color="#e8e8f0",
            justify="left",
            wraplength=360,
        ).pack(anchor="w", fill="x", padx=18, pady=(0, 14))

        btn_frame = ctk.CTkFrame(wrap, fg_color="transparent")
        btn_frame.pack(side="bottom", fill="x", padx=18, pady=(0, 16))

        def choose(value):
            result["value"] = value
            dlg.destroy()

        for idx, label in enumerate(reversed(buttons)):
            is_primary = idx == 0
            ctk.CTkButton(
                btn_frame,
                text=label,
                width=104,
                height=36,
                corner_radius=8,
                fg_color=accent if is_primary else "#3a3a4d",
                hover_color=hover if is_primary else "#4a4a60",
                font=ctk.CTkFont(family=self.FONT, size=13, weight="bold"),
                command=lambda v=label: choose(v),
            ).pack(side="right", padx=(8, 0))

        dlg.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - (dlg.winfo_width() // 2)
        y = self.winfo_rooty() + (self.winfo_height() // 2) - (dlg.winfo_height() // 2)
        dlg.geometry(f"+{max(0, x)}+{max(0, y)}")
        dlg.protocol("WM_DELETE_WINDOW", lambda: choose(buttons[-1] if buttons else "OK"))
        dlg.wait_window()
        return result["value"]

    def _alert(self, title, message, kind="info"):
        self._show_dialog(title, message, kind=kind, buttons=("OK",))

    def _confirm(self, title, message):
        return self._show_dialog(title, message, kind="warning", buttons=("Không", "Có")) == "Có"

    # ===== AUTO UPDATE CHECKER =====
    @staticmethod
    def _version_tuple(value):
        parts = re.findall(r'\d+', str(value or ''))
        return tuple(int(x) for x in parts[:4]) if parts else (0,)

    @staticmethod
    def _find_release_exe_asset(release_data):
        assets = release_data.get('assets') or []
        exe_assets = [a for a in assets if str(a.get('name', '')).lower().endswith('.exe')]
        if not exe_assets:
            return None
        preferred = [a for a in exe_assets if 'setup' not in str(a.get('name', '')).lower()]
        return (preferred or exe_assets)[0]

    def _check_for_updates(self):
        """Automatically install newer GitHub release when it contains an .exe asset."""
        try:
            time.sleep(3)
            api_url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
            req = urllib.request.Request(api_url, headers={
                'User-Agent': 'ProVideoDownloader',
                'Accept': 'application/vnd.github.v3+json'
            })
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode('utf-8'))
            latest_tag = data.get('tag_name', '').lstrip('v')
            if not latest_tag:
                return
            if self._version_tuple(latest_tag) <= self._version_tuple(APP_VERSION):
                return
            asset = self._find_release_exe_asset(data)
            if asset and asset.get('browser_download_url'):
                self.after(0, lambda: self.status.configure(text=f"Auto updating to v{latest_tag}...", text_color="#f0c070"))
                self._download_and_install_update(latest_tag, asset['browser_download_url'])
            else:
                release_url = data.get('html_url', f'https://github.com/{GITHUB_REPO}/releases/latest')
                self.after(0, lambda: self._show_update_missing_asset_dialog(latest_tag, release_url))
        except Exception:
            pass

    def _download_and_install_update(self, new_version, download_url):
        """Download new exe, then spawn a small updater script to replace this exe after exit."""
        try:
            current_exe = sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(__file__)
            if not current_exe.lower().endswith('.exe'):
                self.after(0, lambda: self._show_update_dialog(new_version, download_url))
                return
            update_dir = os.path.join(tempfile.gettempdir(), 'pro_video_downloader_update')
            os.makedirs(update_dir, exist_ok=True)
            new_exe = os.path.join(update_dir, f'Pro_VideoDownloader_v{new_version}.exe')
            req = urllib.request.Request(download_url, headers={'User-Agent': 'ProVideoDownloader'})
            with urllib.request.urlopen(req, timeout=60) as resp, open(new_exe, 'wb') as f:
                shutil.copyfileobj(resp, f)
            if os.path.getsize(new_exe) < 1024 * 1024:
                raise RuntimeError('Downloaded update is too small')
            bat_path = os.path.join(update_dir, 'apply_update.bat')
            bat = """@echo off
setlocal
set "NEW_EXE={new_exe}"
set "TARGET_EXE={current_exe}"
set "PID={pid}"
set /a TRIES=0
:wait_loop
tasklist /FI "PID eq %PID%" 2>nul | find "%PID%" >nul
if not errorlevel 1 (
  set /a TRIES+=1
  if %TRIES% LSS 30 (timeout /t 1 /nobreak >nul & goto wait_loop)
)
set /a COPY_TRIES=0
:copy_loop
copy /Y "%NEW_EXE%" "%TARGET_EXE%" >nul 2>nul
if errorlevel 1 (
  set /a COPY_TRIES+=1
  if %COPY_TRIES% LSS 15 (timeout /t 1 /nobreak >nul & goto copy_loop)
)
start "" "%TARGET_EXE%"
del "%NEW_EXE%" >nul 2>nul
del "%~f0" >nul 2>nul
""".format(new_exe=new_exe, current_exe=current_exe, pid=os.getpid())
            with open(bat_path, 'w', encoding='utf-8') as f:
                f.write(bat.replace('\n', '\r\n'))
            subprocess.Popen(['cmd', '/c', bat_path], close_fds=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            self.after(0, lambda: self.status.configure(
                text=f"Đã tải xong v{new_version}, đang tự khởi động lại...", text_color="#00e0b0"))
            self.after(0, lambda: self._show_toast(
                f"Đang cập nhật lên v{new_version}",
                "App sẽ tự đóng và mở lại bản mới sau 1 giây.",
                kind="success", ttl=3000))
            self.after(1200, self.destroy)
        except Exception as e:
            self.after(0, lambda err=str(e): self._show_update_error_dialog(new_version, download_url, err))

    def _show_update_missing_asset_dialog(self, new_version, release_url):
        self._alert(
            'Missing update file',
            f'Version v{new_version} exists, but the GitHub release has no .exe asset, so auto-update cannot install it.\n\n'
            'Upload Pro_VideoDownloader_HoangDuc.exe to the release Assets for auto-update to work.',
            'warning'
        )
        webbrowser.open(release_url)

    def _show_update_error_dialog(self, new_version, download_url, error):
        msg = f'Could not auto-update to v{new_version}:\n{error}\n\nOpen the download page?'
        if self._confirm('Update failed', msg):
            webbrowser.open(download_url)

    def _show_update_dialog(self, new_version, download_url):
        """Manual fallback for non-frozen/dev runs."""
        msg = f'Current version: v{APP_VERSION}\nNew version: v{new_version}\n\nOpen the download page?'
        if self._confirm('Update available', msg):
            webbrowser.open(download_url)

    # ===== FOLDER PICKER =====
    def _open_download_folder(self):
        """Mo thu muc tai. Tao truoc neu chua ton tai (chua tai gi lan nao)."""
        try:
            os.makedirs(self.download_path, exist_ok=True)
            os.startfile(self.download_path)
        except Exception as e:
            self._alert("Lỗi", f"Không mở được thư mục:\n{self.download_path}\n\n{e}", "error")

    def _pick_folder(self):
        chosen = filedialog.askdirectory(title="Chọn thư mục lưu video", initialdir=self.download_path)
        if chosen:
            self.download_path = os.path.normpath(chosen)
            if not os.path.exists(self.download_path):
                os.makedirs(self.download_path)
            self.path_label.configure(text=f"📍 {self.download_path}")
            save_config({'download_path': self.download_path})

    def _import_cookie_file(self):
        """Nạp cookie cho bất kỳ nền tảng nào (tự nhận diện Douyin/TikTok/IG/FB/X...)."""
        choice = self._show_dialog(
            "Nạp cookie đa nền tảng",
            "Douyin, Instagram, Facebook, X/Twitter... thường cần phiên đăng nhập để tải được video.\n\n"
            "• Chọn file: nạp cookies.txt đã xuất sẵn (tiện ích 'Get cookies.txt'), app tự nhận nền tảng.\n"
            "• Dùng trình duyệt: cho phép app đọc cookie Chrome/Edge/Firefox trên máy này.",
            kind="warning",
            buttons=("Hủy", "Chọn file", "Dùng trình duyệt")
        )
        if choice == "Dùng trình duyệt":
            self.auto_browser_cookies_ok = True
            save_config({'auto_browser_cookies_ok': True})
            self.status.configure(text="Đã bật tự động dùng cookie trình duyệt.", text_color="#00d084")
            self._alert("Cookie", "Đã bật tự động dùng cookie trình duyệt cho mọi nền tảng.\n\nNếu Chrome đang mở và bị khóa cookie, hãy đóng hết cửa sổ Chrome rồi thử lại.", "success")
            return
        if choice != "Chọn file":
            return
        chosen = filedialog.askopenfilename(
            title="Chọn file cookies.txt",
            filetypes=[("Cookie text files", "*.txt"), ("All files", "*.*")]
        )
        if not chosen:
            return
        slug = detect_cookie_slug(chosen) or 'cookies'
        target = os.path.join(DATA_DIR, f'{slug}_cookies.txt' if slug != 'cookies' else 'cookies.txt')
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            shutil.copyfile(chosen, target)
            name = slug if slug != 'cookies' else 'chung'
            self.status.configure(text=f"Đã nạp cookie {name}. Hãy tải lại link.", text_color="#00d084")
            self._alert("Cookie", f"Đã lưu cookie [{name}] vào:\n{target}\n\nHãy bấm tải lại link.", "success")
        except Exception as e:
            self._alert("Cookie", f"Không lưu được file cookie:\n{e}", "error")

    def _import_instagram_cookie(self):
        self._import_cookie_file()

    # ===== HISTORY =====
    def _refresh_hist(self):
        self.hist_text.configure(state="normal"); self.hist_text.delete("1.0", "end")
        if not self.history:
            self.hist_text.insert("1.0", "Chưa có video nào. Hãy tải video đầu tiên! 🎬")
        else:
            lines = []
            for i, h in enumerate(reversed(self.history[-100:]), 1):
                lines.append(f"{i}. {h.get('title','N/A')}\n   🔗 {h.get('url','')[:60]}...\n   📅 {h.get('time','')}  •  📁 {h.get('type','video')}")
            self.hist_text.insert("1.0", "\n\n".join(lines))
        self.hist_text.configure(state="disabled")
        self.hist_count.configure(text=f"📊 Đã tải: {len(self.history)} video")

    def clear_history(self):
        if self._confirm("Xác nhận", "Xóa toàn bộ lịch sử?"):
            self.history = []; save_history([]); self._refresh_hist()

    # ===== CHANNEL SCAN =====
    def on_scan(self):
        urls = extract_urls(self.chan_url.get().strip())
        if not urls: self._alert("Lỗi", "Nhập URL kênh!", "error"); return
        url = urls[0]
        self.btn_scan.configure(state="disabled"); self.chan_info.configure(text="🔍 Đang quét kênh...")
        self.chan_list.configure(state="normal"); self.chan_list.delete("1.0", "end"); self.chan_list.configure(state="disabled")
        threading.Thread(target=self._scan_worker, args=(url,), daemon=True).start()

    def _get_limit(self):
        v = self.chan_limit.get()
        if v == "Tất cả": return None
        return int(v.split()[0])

    def _scan_worker(self, url):
        try:
            limit = self._get_limit()
            platform = detect_platform(url)
            base_extra = {
                'extract_flat': True,
                'skip_download': True,
                'noplaylist': False,
                'socket_timeout': 30,
            }
            if limit:
                base_extra['playlistend'] = limit
            candidates = [{}]
            for path in platform_cookie_files(platform):
                candidates.append({'cookiefile': path})
            for spec in cookie_specs_for(platform)[:3]:
                candidates.append({'cookiesfrombrowser': spec})
            info = None
            last_err = None
            for cand in candidates:
                opts = dc.common_ytdlp_opts(platform=platform, extra={**base_extra, **cand})
                try:
                    with yt_dlp.YoutubeDL(opts) as ydl:
                        info = ydl.extract_info(url, download=False)
                    if info:
                        break
                except Exception as e:
                    last_err = e
                    if cand and is_cookie_error(str(e)):
                        continue
                    if not cand and not (_is_bot_challenge_error(str(e)) or 'login' in str(e).lower()):
                        raise
            if not info:
                raise last_err or RuntimeError("Không lấy được danh sách video từ kênh")
            entries = info.get('entries', [])
            if not entries and info.get('id'):
                entries = [info]
            self._chan_videos = []
            for e in entries:
                if e:
                    item_url = entry_to_url(e)
                    if item_url:
                        self._chan_videos.append({'url': item_url, 'title': e.get('title', 'N/A')})
            n = len(self._chan_videos)
            channel = info.get('channel', '') or info.get('uploader', '') or info.get('title', 'Kênh')
            platform = detect_platform(url, info)
            self.after(0, lambda: self.chan_info.configure(text=f"✅ [{platform}] Tìm thấy {n} video trong kênh: {channel}"))
            self.after(0, lambda: self.btn_scan.configure(state="normal"))
            self.after(0, lambda: self.btn_chan_dl.configure(state="normal"))
            # Show list
            lines = [f"{i+1}. {v['title']}" for i, v in enumerate(self._chan_videos[:100])]
            txt = "\n".join(lines)
            if n > 100: txt += f"\n... và {n-100} video khác"
            self.after(0, lambda: (self.chan_list.configure(state="normal"), self.chan_list.delete("1.0","end"), self.chan_list.insert("1.0", txt), self.chan_list.configure(state="disabled")))
        except Exception as e:
            err_clean = dc.strip_ansi(str(e)).splitlines()[0][:100]
            self.after(0, lambda msg=err_clean: self.chan_info.configure(text=f"❌ Lỗi: {msg}"))
            self.after(0, lambda: self.btn_scan.configure(state="normal"))

    def _all_dl_buttons(self):
        """Moi nut co the khoi dong mot job tai."""
        names = ('btn_single', 'btn_bulk', 'btn_chan_dl', 'btn_thumb', 'btn_thumb_bulk')
        return [getattr(self, n) for n in names if hasattr(self, n)]

    def _set_busy(self, busy):
        """Khoa/mo tat ca nut tai cung luc. Tranh 2 job chay song song ghi de
        progress bar / status / history cua nhau."""
        self._busy = busy
        state = "disabled" if busy else "normal"
        for b in self._all_dl_buttons():
            try:
                b.configure(state=state)
            except Exception:
                pass
        # "Tai tat ca" (kenh) chi bat khi da co ket qua quet kenh
        if not busy and not getattr(self, '_chan_videos', None):
            try:
                self.btn_chan_dl.configure(state="disabled")
            except Exception:
                pass

    def _reject_if_busy(self):
        if self._busy:
            self._alert("Đang bận", "Đang có video tải dở. Chờ xong rồi hãy tải tiếp.", "warning")
            return True
        return False

    def on_chan_download(self):
        if self._reject_if_busy(): return
        if not self._chan_videos: self._alert("Lỗi", "Quét kênh trước!", "error"); return
        urls = [v['url'] for v in self._chan_videos if v['url']]
        q = self.q_chan.get()
        self._set_busy(True)
        threading.Thread(target=self._download_engine_safe, args=(urls, q, True), daemon=True).start()

    # ===== DOWNLOADS =====
    def on_single(self):
        if self._reject_if_busy(): return
        urls = extract_urls(self.single_url.get().strip())
        if not urls: self._alert("Lỗi", "Nhập link!", "error"); return
        self._set_busy(True)
        threading.Thread(target=self._download_engine_safe, args=([urls[0]], self.q_menu.get()), daemon=True).start()

    def on_bulk(self):
        if self._reject_if_busy(): return
        txt = self.bulk_text.get("1.0", "end").strip()
        if not txt: self._alert("Lỗi", "Dán link!", "error"); return
        urls = extract_urls(txt)
        if not urls: self._alert("Lỗi", "Không tìm thấy link hợp lệ!", "error"); return
        self._set_busy(True)
        threading.Thread(target=self._download_engine_safe, args=(urls, self.q_bulk.get()), daemon=True).start()

    def _paste_to(self, entry):
        """Quick-paste only clean URLs from clipboard/share text."""
        try:
            clip = self.clipboard_get()
            urls = extract_urls(clip)
            value = urls[0] if urls else clip.strip()
            if value:
                entry.delete(0, "end")
                entry.insert(0, value)
                if urls:
                    self.status.configure(text=f"Đã nhận diện link: {detect_platform(value)}", text_color="#55efc4")
        except: pass

    def _set_entry_url(self, entry, url):
        try:
            if entry.get().strip() != url:
                entry.delete(0, "end")
                entry.insert(0, url)
        except:
            pass

    def _append_bulk_url(self, textbox, url):
        try:
            current = textbox.get("1.0", "end")
            if url in extract_urls(current):
                return
            prefix = "" if not current.strip() else "\n"
            textbox.insert("end", f"{prefix}{url}")
        except:
            pass

    def _accept_clipboard_url(self, url):
        try:
            selected = self.tabview.get()
        except:
            selected = ""
        if "Hàng" in selected or "Loạt" in selected:
            self._append_bulk_url(self.bulk_text, url)
        elif "Quét" in selected or "Kênh" in selected:
            self._set_entry_url(self.chan_url, url)
        elif "Thumbnail" in selected:
            self._set_entry_url(self.thumb_url, url)
        else:
            self._set_entry_url(self.single_url, url)
        self.status.configure(text=f"Đã tự nhận diện link {detect_platform(url)} từ clipboard", text_color="#55efc4")

    def _watch_clipboard(self):
        try:
            clip = self.clipboard_get()
            if clip != self._last_clipboard_text:
                self._last_clipboard_text = clip
                urls = extract_urls(clip)
                if urls and urls[0] != self._last_clipboard_url:
                    self._last_clipboard_url = urls[0]
                    self._accept_clipboard_url(urls[0])
        except:
            pass
        self.after(900, self._watch_clipboard)

    def _download_engine_safe(self, *a, **kw):
        """Bao dam _busy luon duoc mo khoa du engine co crash giua chung."""
        try:
            self._download_engine(*a, **kw)
        finally:
            self.after(0, lambda: self._set_busy(False))

    def _thumb_work_safe(self, *a, **kw):
        try:
            self._thumb_work(*a, **kw)
        finally:
            self.after(0, lambda: self._set_busy(False))

    def _download_engine(self, urls, quality, is_channel=False):
        os.makedirs(self.download_path, exist_ok=True)
        has_ff = dc.has_ffmpeg()
        global HAS_FFMPEG, FORMAT_MAP
        HAS_FFMPEG = has_ff
        FORMAT_MAP = get_format_map()

        total = len(urls); ok = 0; failures = []
        fmt = FORMAT_MAP.get(quality, "bestvideo+bestaudio/best" if has_ff else "best[ext=mp4]/best")
        is_mp3 = quality == "Chỉ Lấy Nhạc (MP3)"
        ydl_opts = dc.common_ytdlp_opts(extra={
            'format': fmt,
            'progress_hooks': [self._hook],
            'retries': 15,
            'fragment_retries': 15,
            'socket_timeout': 45,
        })
        if has_ff:
            ydl_opts['merge_output_format'] = 'mp4'
        if is_mp3:
            if has_ff:
                ydl_opts['postprocessors'] = [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '192'}]
                ydl_opts.pop('merge_output_format', None)
            else:
                ydl_opts['format'] = 'bestaudio/best'

        expanded = []
        for u in urls:
            if is_list_url(u):
                self.after(0, lambda u=u: self.status.configure(
                    text=f"Link kênh/danh sách, đang lấy từng video: {u[:50]}...", text_color="white"))
                # Tab Kenh dung o Gioi han; o tai le/hang loat khong thay o do nen chi lay 10 video moi nhat
                limit = self._get_limit() if is_channel else SINGLE_LIST_LIMIT
                try:
                    items = expand_list_url(u, limit)
                except Exception as e:
                    items = []
                    failures.append((u, f"Không đọc được danh sách video: {dc.strip_ansi(str(e)).splitlines()[0][:150]}"))
                expanded.extend(x for x in items if x not in expanded)
            elif u not in expanded:
                expanded.append(u)
        urls = expanded
        total = len(urls)

        self.after(0, lambda: (self.pbar.grid(), self.pbar.set(0)))
        for i, url in enumerate(urls):
            try:
                self.after(0, lambda idx=i+1, u=url: self.status.configure(
                    text=f"[{idx}/{total}] Đang tải: {u[:50]}...", text_color="white"))
                tmp = os.path.join(self.download_path, f"_tmp_{threading.get_ident()}_{i}.%(ext)s")
                info = None
                src = None
                last_err = ""
                platform = detect_platform(url)
                failed_cookie_browsers = set()

                allow_browser_cookies = self.auto_browser_cookies_ok or not is_instagram_url(url)
                for attempt_label, extra_opts in download_attempts_for(url, allow_browser_cookies=allow_browser_cookies):
                    cookie_browser = None
                    try:
                        if extra_opts.get('_fallback_source'):
                            self.after(0, lambda label=attempt_label, p=platform: self.status.configure(
                                text=f"[{i+1}/{total}] {p}: đang tải ({label})...", text_color="#f0c070"))
                            alt = tikwm_info(url)
                            if alt and alt.get('direct_url'):
                                alt_path = tmp.replace('%(ext)s', 'mp4')
                                download_binary(alt['direct_url'], alt_path, referer=PLATFORM_REFERERS.get(platform))
                                info, src = alt, alt_path
                                break
                            continue
                        cookie_spec = extra_opts.get('cookiesfrombrowser') if extra_opts else None
                        cookie_browser = cookie_spec[0] if isinstance(cookie_spec, tuple) and cookie_spec else None
                        if cookie_browser and cookie_browser in failed_cookie_browsers:
                            continue
                        attempt_opts = dict(ydl_opts)
                        attempt_opts['http_headers'] = dict(ydl_opts.get('http_headers') or {})
                        yt_fallback_prog = bool(extra_opts.get('_yt_fallback_prog'))
                        # Merge extractor_args instead of overwriting
                        if extra_opts.get('extractor_args'):
                            merged_ea = dict(ydl_opts.get('extractor_args') or {})
                            merged_ea.update(extra_opts['extractor_args'])
                            attempt_opts['extractor_args'] = merged_ea
                        extra_copy = {k: v for k, v in extra_opts.items() if k not in ('extractor_args', '_yt_fallback_prog')}
                        attempt_opts['http_headers'].update(platform_headers(platform))
                        if is_instagram_url(url):
                            attempt_opts.update({
                                'socket_timeout': 20,
                                'retries': 3,
                                'fragment_retries': 3,
                                'extractor_retries': 1,
                                'concurrent_fragment_downloads': 12,
                                'http_chunk_size': 20971520,
                            })
                        if yt_fallback_prog and not is_mp3:
                            attempt_opts['format'] = 'best[ext=mp4]/best'
                        attempt_opts.update(extra_copy)
                        attempt_opts['outtmpl'] = {'default': tmp}
                        self.after(0, lambda label=attempt_label, p=platform: self.status.configure(
                            text=f"[{i+1}/{total}] {p}: đang tải ({label})...", text_color="white"))
                        with yt_dlp.YoutubeDL(attempt_opts) as ydl:
                            info = ydl.extract_info(url, download=True)
                            if info:
                                prefer = ".mp3" if is_mp3 else (".mp4" if has_ff else None)
                                src = dc.resolve_downloaded_file(ydl, info, tmp, prefer_ext=prefer) or ydl.prepare_filename(info)
                        if info and src and os.path.exists(src):
                            break
                        info = None
                        src = None
                    except Exception as e:
                        err = dc.strip_ansi(str(e)).split('\n')[0][:180]
                        if dc.is_extractor_stale_error(err):
                            dc.check_and_update_ytdlp_async(force=True)
                        if cookie_browser and is_cookie_error(err):
                            failed_cookie_browsers.add(cookie_browser)
                            # Cookie trinh duyet bi khoa chi la duong du phong: giu loi that cua lan thu truoc
                            last_err = last_err or err
                        else:
                            last_err = err
                        info = None
                        src = None

                if not info:
                    # === NGUON PHU: tikwm / instagram public / cobalt-resolver ===
                    self.after(0, lambda p=platform: self.status.configure(
                        text=f"[{i+1}/{total}] {p}: đang thử nguồn phụ...", text_color="#f0c070"))
                    try:
                        info, src = fallback_download(url, tmp, platform)
                    except Exception as e:
                        last_err = dc.strip_ansi(str(e)).split('\n')[0][:180] or last_err
                        info, src = None, None
                    if not info:
                        failures.append((url, platform_error_hint(platform, last_err)))
                        continue

                raw = info.get('fulltitle') or info.get('title') or ''
                if len(raw) < 5:
                    d = info.get('description', '')
                    if d: raw = d.split('\n')[0]
                if not raw: raw = info.get('alt_title') or 'video'
                clean = clean_filename(raw, info.get('id', 'x'))
                if is_mp3 and src:
                    mp3 = os.path.splitext(src)[0] + ".mp3"
                    if os.path.exists(mp3):
                        src = mp3
                    elif has_ff and not src.lower().endswith('.mp3') and os.path.exists(src):
                        # File tu nguon phu hoac fallback la mp4/webm -> tach nhac ra mp3 cho dung lua chon
                        ff_bin = dc.find_ffmpeg() or 'ffmpeg'
                        try:
                            subprocess.run(
                                [ff_bin, '-y', '-i', src, '-vn', '-acodec', 'libmp3lame', '-b:a', '192k', mp3],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                            )
                            if os.path.exists(mp3) and os.path.getsize(mp3) > 0:
                                try:
                                    os.remove(src)
                                except:
                                    pass
                                src = mp3
                        except:
                            pass
                if src and not os.path.exists(src):
                    src = dc.resolve_downloaded_file(None, info, tmp, prefer_ext=".mp3" if is_mp3 else (".mp4" if has_ff else None))
                if src and os.path.exists(src):
                    ext = os.path.splitext(src)[1] or (".mp3" if is_mp3 else ".mp4")
                    dst = os.path.join(self.download_path, f"{clean}{ext}")
                    c = 1
                    while os.path.exists(dst):
                        dst = os.path.join(self.download_path, f"{clean} ({c}){ext}"); c += 1
                    os.replace(src, dst); ok += 1
                    self.history.append({"url": url, "title": clean, "type": "mp3" if is_mp3 else "video", "time": time.strftime("%Y-%m-%d %H:%M")})
                else:
                    failures.append((url, "File không tồn tại sau khi tải"))
            except Exception as e:
                err_short = dc.strip_ansi(str(e)).split('\n')[0][:140]
                failures.append((url, err_short))
                self.after(0, lambda err=err_short: self.status.configure(
                    text=f"❌ {err[:70]}", text_color="#ff7675"))
            finally:
                # Don file tam con sot (_tmp_..., .part, .ytdl) khi tai loi giua chung.
                # File thanh cong da duoc os.replace di noi khac nen khong bi dinh.
                try:
                    import glob as _glob
                    patt = os.path.join(self.download_path, f"_tmp_{threading.get_ident()}_{i}*")
                    for junk in _glob.glob(patt):
                        try:
                            os.remove(junk)
                        except Exception:
                            pass
                except Exception:
                    pass
        # Batch save history once
        save_history(self.history)
        # Record download visits (gui len Google Sheet + local)
        if ok > 0:
            record_visits_batch('download', ok)
            self.after(0, lambda t=self._chart_total + ok: self._set_chart_data(self._chart_data, t))
            threading.Thread(target=self._refresh_chart_from_api, daemon=True).start()
        self.after(0, lambda: self._finish(ok, total, is_channel, failures))

    def _finish(self, ok, total, is_channel=False, failures=None):
        failures = failures or []
        # Link kenh khong doc duoc danh sach thi total=0 nhung van co loi: dem theo so loi, khong bao 0/0
        total = max(total, ok + len(failures))
        self._set_busy(False)
        self.pbar.set(1.0 if ok > 0 else 0)
        self.status.configure(text=f"✅ Thành công {ok}/{total}!" if ok > 0 else f"❌ Thất bại {total}/{total}", text_color="white")
        self._refresh_hist()
        if ok > 0 and not failures:
            self._alert("Kết quả", f"✅ Đã tải {ok}/{total} {'video từ kênh' if is_channel else 'video'}.\n📁 {self.download_path}", "success")
        elif ok > 0 and failures:
            detail = "\n".join([f"❌ {u[:60]}\n   ↳ {e[:160]}" for u, e in failures[:8]])
            if len(failures) > 8: detail += f"\n... và {len(failures)-8} link khác thất bại"
            self._alert("Kết quả", f"✅ Thành công: {ok}/{total}\n❌ Thất bại: {len(failures)}\n\n{detail}", "warning")
        elif failures:
            detail = "\n".join([f"❌ {u[:60]}\n   ↳ {e[:180]}" for u, e in failures[:6]])
            if len(failures) > 6: detail += f"\n... và {len(failures)-6} link khác"
            self._alert("Thất bại", f"Không tải được {total} video.\n\n{detail}\n\n💡 Kiểm tra lại link hoặc kết nối mạng.", "error")
        elif total > 0:
            self._alert("Thất bại", "Không tải được video.\n💡 Kiểm tra link hoặc kết nối mạng.", "error")

    def _hook(self, d):
        if d.get('status') == 'downloading':
            now = time.time()
            if now - self._last_hook_time < 0.25: return
            self._last_hook_time = now
            try:
                dl_b = d.get('downloaded_bytes') or 0
                tot_b = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
                if tot_b > 0:
                    p = max(0.0, min(1.0, float(dl_b) / float(tot_b)))
                    pct_txt = f"{p * 100:.1f}%"
                else:
                    pct_raw = dc.strip_ansi(d.get('_percent_str', '0%')).replace('%', '').strip()
                    p = max(0.0, min(1.0, float(pct_raw) / 100.0)) if pct_raw and pct_raw != 'N/A' else 0.0
                    pct_txt = f"{p * 100:.1f}%"
                spd = dc.strip_ansi(d.get('_speed_str', '')).strip()
                eta = dc.strip_ansi(d.get('_eta_str', '')).strip()
                info_parts = [f"Đang tải: {pct_txt}"]
                if spd and spd != 'Unknown B/s':
                    info_parts.append(spd)
                if eta and eta != 'Unknown':
                    info_parts.append(f"ETA: {eta}")
                status_txt = " | ".join(info_parts)
                self.after(0, lambda val=p: self.pbar.set(val))
                self.after(0, lambda txt=status_txt: self.status.configure(text=txt))
            except Exception:
                pass
        elif d.get('status') == 'finished':
            self.after(0, lambda: (self.pbar.set(0.95), self.status.configure(text="Đang ghép file và hoàn thiện...")))

    # ===== THUMBNAIL =====
    def on_thumb(self):
        if self._reject_if_busy(): return
        urls = extract_urls(self.thumb_url.get().strip())
        if not urls: self._alert("Lỗi", "Nhập link!", "error"); return
        self._set_busy(True); self.thumb_info.configure(text="⏳ Đang tải...")
        threading.Thread(target=self._thumb_work_safe, args=([urls[0]],), daemon=True).start()

    def on_thumb_bulk(self):
        if self._reject_if_busy(): return
        txt = self.thumb_bulk.get("1.0", "end").strip()
        urls = extract_urls(txt)
        if not urls: self._alert("Lỗi", "Dán link!", "error"); return
        self._set_busy(True)
        threading.Thread(target=self._thumb_work_safe, args=(urls,), daemon=True).start()

    def _thumb_work(self, urls):
        os.makedirs(self.download_path, exist_ok=True)
        ok = 0
        failures = []
        ydl_opts = dc.common_ytdlp_opts(extra={
            'skip_download': True,
            'socket_timeout': 30,
        })
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            for i, url in enumerate(urls):
                try:
                    self.after(0, lambda idx=i+1: self.thumb_info.configure(text=f"⏳ [{idx}/{len(urls)}]..."))
                    info = ydl.extract_info(url, download=False)
                    orig_thumb = info.get('thumbnail')
                    thumbs = info.get('thumbnails') or []
                    if thumbs:
                        orig_thumb = (thumbs[-1].get('url') or orig_thumb)
                    title = clean_filename(info.get('title', 'thumb'), info.get('id', 'x'))
                    vid_id = info.get('id', '')
                    thumb_candidates = []
                    if 'youtube' in (info.get('extractor') or '').lower() and vid_id:
                        thumb_candidates.extend([
                            f"https://img.youtube.com/vi/{vid_id}/maxresdefault.jpg",
                            f"https://img.youtube.com/vi/{vid_id}/sddefault.jpg",
                            f"https://img.youtube.com/vi/{vid_id}/hqdefault.jpg",
                        ])
                    if orig_thumb and orig_thumb not in thumb_candidates:
                        thumb_candidates.append(orig_thumb)
                    saved = False
                    last_dl_err = None
                    for cand_thumb in thumb_candidates:
                        try:
                            parsed = urllib.parse.urlparse(cand_thumb)
                            ext = os.path.splitext(parsed.path)[1].lower()
                            if ext not in ('.jpg', '.jpeg', '.png', '.webp'):
                                ext = '.jpg'
                            path = os.path.join(self.download_path, f"{title}_thumb{ext}")
                            c = 1
                            while os.path.exists(path):
                                path = os.path.join(self.download_path, f"{title}_thumb ({c}){ext}"); c += 1
                            download_binary(cand_thumb, path, referer=url)
                            if os.path.isfile(path) and os.path.getsize(path) > 512:
                                saved = True
                                ok += 1
                                self.history.append({"url": url, "title": title, "type": "thumbnail", "time": time.strftime("%Y-%m-%d %H:%M")})
                                break
                            try:
                                os.remove(path)
                            except Exception:
                                pass
                        except Exception as dl_e:
                            last_dl_err = dl_e
                    if not saved:
                        failures.append((url, str(last_dl_err or "Không tìm thấy thumbnail").split('\n')[0][:120]))
                except Exception as e:
                    failures.append((url, dc.strip_ansi(str(e)).split('\n')[0][:120]))
        if ok > 0:
            self.after(0, lambda t=self._chart_total + ok: self._set_chart_data(self._chart_data, t))
            threading.Thread(target=self._refresh_chart_from_api, daemon=True).start()
        save_history(self.history)
        self.after(0, lambda: self.thumb_info.configure(text=f"✅ Đã tải {ok}/{len(urls)} thumbnail" if not failures else f"⚠️ Tải {ok}/{len(urls)} thumbnail, lỗi {len(failures)} link"))
        self.after(0, lambda: self._set_busy(False))
        self.after(0, self._refresh_hist)

    # ===== COFFEE FOOTER =====
    def _build_coffee_footer(self):
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.grid(row=6, column=0, pady=(0, 8), sticky="ew")
        foot.grid_columnconfigure(0, weight=1)
        foot.grid_columnconfigure(1, weight=1)
        foot.grid_columnconfigure(2, weight=1)

        # Dev Info (Bottom Left)
        dev_frame = ctk.CTkFrame(foot, fg_color="transparent")
        dev_frame.grid(row=0, column=0, sticky="sw", padx=16)

        dev_lbl = ctk.CTkLabel(dev_frame, text="🌐 ducpt.com", font=ctk.CTkFont(family=self.FONT, size=12, weight="bold"), text_color="#3498db", cursor="hand2")
        dev_lbl.pack(anchor="w")
        dev_lbl.bind("<Button-1>", lambda e: webbrowser.open("https://ducpt.com"))

        dev_sub = ctk.CTkLabel(dev_frame, text="Hỗ trợ & Công cụ", font=ctk.CTkFont(family=self.FONT, size=10), text_color="#7f8c8d", cursor="hand2")
        dev_sub.pack(anchor="w")
        dev_sub.bind("<Button-1>", lambda e: webbrowser.open("https://ducpt.com/autopin"))

        # Coffee Info (Centered)
        coffee_frame = ctk.CTkFrame(foot, fg_color="transparent")
        coffee_frame.grid(row=0, column=1)

        # Load coffee.png
        coffee_path = resource_path("coffee.png")
        try:
            ci = Image.open(coffee_path)
            self._coffee_img = ctk.CTkImage(light_image=ci, dark_image=ci, size=(60, 60))
        except:
            self._coffee_img = None
        # Coffee icon label
        if self._coffee_img:
            self.coffee_lbl = ctk.CTkLabel(coffee_frame, image=self._coffee_img, text="", fg_color="transparent", cursor="hand2")
        else:
            self.coffee_lbl = ctk.CTkLabel(coffee_frame, text="☕", font=ctk.CTkFont(size=36), text_color="#e67e22", cursor="hand2")
        self.coffee_lbl.pack()
        self.coffee_lbl.bind("<Button-1>", lambda e: webbrowser.open("https://ducpt.com/autopin"))
        support_lbl = ctk.CTkLabel(coffee_frame, text="ducpt.com/autopin ☕", font=ctk.CTkFont(family=self.FONT, size=10), text_color="#665544", cursor="hand2")
        support_lbl.pack()
        support_lbl.bind("<Button-1>", lambda e: webbrowser.open("https://ducpt.com/autopin"))

        self._qr_popup = None
        self._qr_ctk_img = None

    def _show_qr(self, event=None):
        pass

    def _schedule_hide_qr(self, event=None):
        pass

    def _try_hide_qr(self):
        pass

    # ===== USER CHART =====
    def _register_and_fetch_count(self):
        """Record 'open' visit → POST lên Google Sheet → hiển thị tổng toàn cầu."""
        # Record this app open (POST to API + local)
        _, api_result = record_visit('open')
        # Doc active_now + announcement ngay lan mo app dau tien
        self._apply_api_extras(api_result)
        # If API returned data, use it directly
        global_stats = normalize_global_stats(api_result)
        if global_stats:
            total = global_stats['total']
            daily = global_stats['daily']
            self._global_stats = api_result
            self.after(0, lambda: self._set_chart_data(daily, total, "online"))
        else:
            # Fallback to local
            self.after(0, self._refresh_chart_from_cache)
        # Auto-refresh chart every 60 seconds (fetch from API)
        self._auto_refresh_chart()

    def _auto_refresh_chart(self):
        """Periodically refresh chart from Google Sheet API."""
        threading.Thread(target=self._refresh_chart_from_api, daemon=True).start()
        self.after(120000, self._auto_refresh_chart)

    def _refresh_chart_from_api(self):
        """Fetch global stats from API in background thread."""
        stats = fetch_global_stats()
        self._apply_api_extras(stats)
        global_stats = normalize_global_stats(stats)
        if global_stats:
            total = global_stats['total']
            daily = global_stats['daily']
            self._global_stats = stats
            self.after(0, lambda: self._set_chart_data(daily, total, "online"))
        else:
            self.after(0, self._refresh_chart_from_cache)

    def _refresh_chart_from_cache(self):
        """Fallback: đọc local visits khi không có mạng."""
        visits = load_visits()
        floor = get_usage_total_floor()
        total = max(floor, BASE_VISITS + len(visits))
        effective_base = max(BASE_VISITS, total - len(visits))
        daily = get_daily_breakdown_local(visits, effective_base, event_type=None)
        self._set_chart_data(daily, total, "offline")

    def _set_chart_data(self, daily, total, source=""):
        """Set chart data and start animation."""
        total = int(total or 0)
        remember_usage_total(total)
        self._chart_data = daily
        self._chart_total = total
        try:
            suffix = " • online" if source == "online" else (" • offline" if source == "offline" else "")
            self.total_lbl.configure(text=f"📊 {int(total):,} Lượt sử dụng app của Đức{suffix}")
        except: pass
        self._chart_anim = 0.0
        self._animate_chart()

    def _animate_chart(self):
        """Animate bars growing up."""
        if self._chart_anim < 1.0:
            self._chart_anim = min(1.0, self._chart_anim + 0.06)
            self._draw_chart(self._chart_anim)
            self.after(25, self._animate_chart)
        else:
            self._draw_chart(1.0)

    def _draw_chart(self, progress):
        """Draw the bar chart matching the reference style."""
        c = self.chart_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 80 or h < 60:
            return

        BAR_COLOR = "#4f9dd6"
        TODAY_COLOR = SK_ACCENT
        GRID_COLOR = "#242a42"

        data = self._chart_data
        if not data:
            c.create_text(w // 2, h // 2, text="Chờ kết nối...", fill="#555",
                          font=(self.FONT, 11))
            return

        n = len(data)
        max_val = max((d.get('count', 0) for d in data), default=1) or 1
        chart_top = 8
        chart_bottom = h - 8
        chart_h = chart_bottom - chart_top
        pad_x = 16
        total_w = w - pad_x * 2
        gap = max(1, total_w // (n * 5))  # thin gaps
        bar_w = max(3, (total_w - gap * (n - 1)) // n)
        start_x = pad_x + (total_w - (bar_w + gap) * n + gap) // 2

        # Horizontal grid lines
        for j in range(1, 4):
            gy = chart_top + chart_h * j // 4
            c.create_line(pad_x, gy, w - pad_x, gy, fill=GRID_COLOR, width=1)

        # Draw bars
        for i, d in enumerate(data):
            count = d.get('count', 0)
            x1 = start_x + i * (bar_w + gap)
            x2 = x1 + bar_w

            bar_h = (count / max_val) * (chart_h - 6) * progress
            if count > 0 and bar_h < 2:
                bar_h = 2
            y_top = chart_bottom - bar_h

            if bar_h > 0:
                fill = TODAY_COLOR if i == n - 1 else BAR_COLOR
                c.create_rectangle(x1, y_top, x2, chart_bottom,
                                   fill=fill, outline="", width=0)

        # Base line
        c.create_line(pad_x, chart_bottom, w - pad_x,
                      chart_bottom, fill="#3a3a55", width=1)

def _run_self_test(out_path=None):
    """Headless runtime verification for frozen EXE without opening any GUI window."""
    report = {"ok": False, "frozen": bool(getattr(sys, "frozen", False)), "app_version": APP_VERSION}
    try:
        report["yt_dlp_version"] = getattr(getattr(yt_dlp, "version", None), "__version__", "")
        report["yt_dlp_source"] = YTDLP_SOURCE
        report["ffmpeg"] = dc.find_ffmpeg()
        report["qjs"] = dc.find_qjs()
        report["js_runtimes"] = list(dc.find_js_runtimes().keys())
        # Verify bundled assets
        assets = {}
        for name in ("icon.ico", "coffee.png", "real_qr.png", "donors.json"):
            p = resource_path(name)
            assets[name] = os.path.getsize(p) if os.path.isfile(p) else -1
        report["assets"] = assets
        Image.open(resource_path("coffee.png")).verify()
        # Verify pin_bridge import + live port check
        import pin_bridge as _pb
        report["pin_bridge_has_khoi_dong"] = hasattr(_pb, "khoi_dong_bridge")
        report["pin_bridge_8765_alive"] = _pb._la_pin_bridge_that(8765)
        # Verify clean-PC YouTube extraction using ONLY bundled qjs.exe
        orig_path = os.environ.get("PATH", "")
        os.environ["PATH"] = r"C:\Windows\System32;C:\Windows"
        try:
            opts = dc.common_ytdlp_opts(platform="YouTube", extra={"format": _FMT_NOFFMPEG["1080p"]})
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info("https://www.youtube.com/watch?v=jNQXAC9IVRw", download=False)
            report["clean_pc_yt_ok"] = bool(info and info.get("id") == "jNQXAC9IVRw")
            report["clean_pc_yt_title"] = (info or {}).get("title")
        finally:
            os.environ["PATH"] = orig_path
        report["ok"] = (
            report["assets"].get("coffee.png", 0) > 100_000
            and bool(report["qjs"])
            and report["pin_bridge_has_khoi_dong"]
            and report["clean_pc_yt_ok"]
        )
    except Exception as e:
        report["error"] = f"{type(e).__name__}: {e}"
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        out_file = None
        if "--self-test-out" in sys.argv:
            idx = sys.argv.index("--self-test-out")
            if idx + 1 < len(sys.argv):
                out_file = sys.argv[idx + 1]
        sys.exit(_run_self_test(out_file))
    threading.Thread(target=start_pin_bridge_thread, daemon=True).start()
    app = VideoDownloaderApp()
    app.mainloop()



