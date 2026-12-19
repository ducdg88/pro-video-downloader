#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
downloader_core.py: Shared runtime core for Pro Video Downloader & Pin Bridge.

Handles:
- Live yt-dlp hot-update (PyPI wheel with SHA256 verification) so frozen .exe builds
  automatically recover when YouTube/TikTok/Facebook change their scripts.
- Bundled QuickJS-ng (qjs.exe) + system deno/node/bun JS runtimes for YouTube EJS.
- Dynamic FFmpeg discovery + one-time background bootstrap on clean user PCs.
- Shared platform detection, cookie lookup, tikwm fallback, file resolution,
  and RFC 5987 safe HTTP Content-Disposition encoding.
"""

import glob
import hashlib
import importlib
import importlib.abc
import importlib.machinery
import importlib.metadata
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import zipfile

APP_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
DATA_DIR = os.path.join(os.path.expanduser("~"), ".pro_video_downloader")
BIN_DIR = os.path.join(DATA_DIR, "bin")
LIVE_YTDLP_DIR = os.path.join(DATA_DIR, "yt_dlp_live")
LIVE_YTDLP_PKG = os.path.join(LIVE_YTDLP_DIR, "pkg")
LIVE_YTDLP_META = os.path.join(LIVE_YTDLP_DIR, "meta.json")

os.makedirs(DATA_DIR, exist_ok=True)

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

PLATFORM_HINTS = [
    (("douyin.com", "iesdouyin.com"), "Douyin"),
    (("tiktok.com", "vm.tiktok.com", "vt.tiktok.com"), "TikTok"),
    (("youtube.com", "youtu.be", "music.youtube.com"), "YouTube"),
    (("facebook.com", "fb.watch", "fb.com"), "Facebook"),
    (("instagram.com",), "Instagram"),
    (("twitter.com", "x.com"), "Twitter/X"),
    (("reddit.com", "redd.it", "v.redd.it", "redditmedia.com"), "Reddit"),
    (("vimeo.com",), "Vimeo"),
    (("dailymotion.com", "dai.ly"), "Dailymotion"),
    (("bilibili.com", "b23.tv"), "Bilibili"),
    (("twitch.tv",), "Twitch"),
    (("soundcloud.com",), "SoundCloud"),
    (("threads.net", "threads.com"), "Threads"),
    (("pinterest.com", "pin.it"), "Pinterest"),
    (("kuaishou.com", "chenzhongtech.com"), "Kuaishou"),
    (("xiaohongshu.com", "xhslink.com"), "Xiaohongshu"),
    (("weibo.com", "weibo.cn"), "Weibo"),
    (("linkedin.com",), "LinkedIn"),
    (("tumblr.com",), "Tumblr"),
    (("rumble.com",), "Rumble"),
    (("odysee.com",), "Odysee"),
    (("vk.com", "vkvideo.ru"), "VK"),
    (("likee.video", "likee.com"), "Likee"),
    (("snapchat.com",), "Snapchat"),
]

PLATFORM_SLUGS = {
    "YouTube": "youtube", "TikTok": "tiktok", "Douyin": "douyin", "Facebook": "facebook",
    "Instagram": "instagram", "Twitter/X": "twitter", "Reddit": "reddit", "Vimeo": "vimeo",
    "Dailymotion": "dailymotion", "Bilibili": "bilibili", "Twitch": "twitch",
    "SoundCloud": "soundcloud", "Threads": "threads", "Pinterest": "pinterest",
    "Kuaishou": "kuaishou", "Xiaohongshu": "xiaohongshu", "Weibo": "weibo",
    "LinkedIn": "linkedin", "Tumblr": "tumblr", "Rumble": "rumble", "Odysee": "odysee",
    "VK": "vk", "Likee": "likee", "Snapchat": "snapchat",
}

PLATFORM_REFERERS = {
    "Douyin": "https://www.douyin.com/",
    "TikTok": "https://www.tiktok.com/",
    "Instagram": "https://www.instagram.com/",
    "Facebook": "https://www.facebook.com/",
    "Twitter/X": "https://x.com/",
    "Threads": "https://www.threads.net/",
    "Bilibili": "https://www.bilibili.com/",
    "Weibo": "https://weibo.com/",
    "Xiaohongshu": "https://www.xiaohongshu.com/",
    "Kuaishou": "https://www.kuaishou.com/",
    "Pinterest": "https://www.pinterest.com/",
}

COOKIE_PLATFORMS = {
    "Douyin", "TikTok", "Instagram", "Facebook", "Twitter/X", "Reddit", "Bilibili",
    "Threads", "Weibo", "Xiaohongshu", "Kuaishou", "Pinterest", "LinkedIn", "YouTube",
    "Vimeo", "Dailymotion",
}

CN_PLATFORMS = {"Douyin", "Bilibili", "Weibo", "Xiaohongshu", "Kuaishou"}


def resource_path(relative_path):
    """Absolute path to resource, works in both dev and PyInstaller frozen mode."""
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def strip_ansi(text):
    return ANSI_RE.sub("", str(text or ""))


def version_tuple(value):
    parts = re.findall(r"\d+", str(value or ""))
    return tuple(int(x) for x in parts[:5]) if parts else (0,)


def _read_version_from_file(version_py_path):
    try:
        with open(version_py_path, "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read(4096)
        m = re.search(r'__version__\s*=\s*[\'"]([^\'"]+)[\'"]', txt)
        return m.group(1).strip() if m else ""
    except Exception:
        return ""


def _detect_bundled_ytdlp_version():
    """Read bundled/installed yt-dlp version WITHOUT importing yt_dlp into sys.modules."""
    if getattr(sys, "frozen", False):
        for finder in sys.meta_path:
            if type(finder).__name__ == "PyiFrozenImporter":
                try:
                    code = finder.get_code("yt_dlp.version")
                    if code:
                        ns = {}
                        exec(code, ns)
                        v = ns.get("__version__")
                        if v:
                            return str(v)
                except Exception:
                    pass
    else:
        try:
            return importlib.metadata.version("yt-dlp")
        except Exception:
            pass
    return "0"


class _LiveYtDlpFinder(importlib.abc.MetaPathFinder):
    """Prioritize yt_dlp from LIVE_YTDLP_PKG ahead of PyInstaller's PyiFrozenImporter."""

    def __init__(self, pkg_root):
        self.pkg_root = pkg_root

    def find_spec(self, fullname, path=None, target=None):
        if fullname != "yt_dlp" and not fullname.startswith("yt_dlp."):
            return None
        search_paths = list(path) if path else [self.pkg_root]
        return importlib.machinery.PathFinder.find_spec(fullname, search_paths, target)


_YTDLP_BOOTSTRAPPED = False
_YTDLP_SOURCE = "bundled"


def bootstrap_live_ytdlp():
    """Load newer live-updated yt_dlp from DATA_DIR if available, else bundled yt_dlp."""
    global _YTDLP_BOOTSTRAPPED, _YTDLP_SOURCE
    if _YTDLP_BOOTSTRAPPED and "yt_dlp" in sys.modules:
        return sys.modules["yt_dlp"], _YTDLP_SOURCE

    live_ver_py = os.path.join(LIVE_YTDLP_PKG, "yt_dlp", "version.py")
    live_ver = _read_version_from_file(live_ver_py) if os.path.isfile(live_ver_py) else ""
    bundled_ver = _detect_bundled_ytdlp_version()

    finder = None
    if live_ver and version_tuple(live_ver) > version_tuple(bundled_ver):
        finder = _LiveYtDlpFinder(LIVE_YTDLP_PKG)
        sys.meta_path.insert(0, finder)
        try:
            mod = importlib.import_module("yt_dlp")
            loaded_ver = getattr(getattr(mod, "version", None), "__version__", "")
            if loaded_ver and version_tuple(loaded_ver) >= version_tuple(live_ver):
                _YTDLP_BOOTSTRAPPED = True
                _YTDLP_SOURCE = f"live:{loaded_ver}"
                return mod, _YTDLP_SOURCE
            raise RuntimeError("Loaded yt_dlp version mismatch")
        except Exception:
            if finder in sys.meta_path:
                sys.meta_path.remove(finder)
            for k in [k for k in list(sys.modules.keys()) if k == "yt_dlp" or k.startswith("yt_dlp.")]:
                sys.modules.pop(k, None)

    mod = importlib.import_module("yt_dlp")
    _YTDLP_BOOTSTRAPPED = True
    _YTDLP_SOURCE = f"bundled:{getattr(getattr(mod, 'version', None), '__version__', bundled_ver)}"
    return mod, _YTDLP_SOURCE


_YTDLP_UPDATE_LOCK = threading.Lock()


def _load_meta():
    try:
        if os.path.isfile(LIVE_YTDLP_META):
            with open(LIVE_YTDLP_META, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def _save_meta(data):
    try:
        os.makedirs(LIVE_YTDLP_DIR, exist_ok=True)
        with open(LIVE_YTDLP_META, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def check_and_update_ytdlp(force=False, min_interval_sec=43200):
    """Download latest yt-dlp wheel from PyPI (SHA256 verified) into LIVE_YTDLP_PKG.
    Returns (updated: bool, version_or_reason: str).
    """
    if not _YTDLP_UPDATE_LOCK.acquire(blocking=False):
        return False, "busy"
    try:
        meta = _load_meta()
        now = time.time()
        if not force and (now - float(meta.get("last_check", 0))) < min_interval_sec:
            return False, "throttled"

        meta["last_check"] = now
        _save_meta(meta)

        yt_mod, _ = bootstrap_live_ytdlp()
        current_ver = getattr(getattr(yt_mod, "version", None), "__version__", "0")
        live_ver_py = os.path.join(LIVE_YTDLP_PKG, "yt_dlp", "version.py")
        disk_ver = _read_version_from_file(live_ver_py) if os.path.isfile(live_ver_py) else "0"
        best_local = current_ver if version_tuple(current_ver) >= version_tuple(disk_ver) else disk_ver

        req = urllib.request.Request(
            "https://pypi.org/pypi/yt-dlp/json",
            headers={"User-Agent": "ProVideoDownloader/yt-dlp-updater", "Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            info = json.loads(resp.read().decode("utf-8", errors="replace"))

        latest_ver = str((info.get("info") or {}).get("version") or "").strip()
        if not latest_ver or version_tuple(latest_ver) <= version_tuple(best_local):
            return False, f"up-to-date:{best_local}"

        wheel = None
        for entry in info.get("urls") or []:
            if entry.get("packagetype") == "bdist_wheel" and str(entry.get("filename", "")).endswith(".whl"):
                wheel = entry
                break
        if not wheel or not wheel.get("url"):
            return False, "no-wheel"

        expected_sha = ((wheel.get("digests") or {}).get("sha256") or "").lower().strip()
        os.makedirs(LIVE_YTDLP_DIR, exist_ok=True)
        tmp_whl = os.path.join(LIVE_YTDLP_DIR, f"yt_dlp_{latest_ver}.whl.part")
        stage_dir = os.path.join(LIVE_YTDLP_DIR, f"stage_{latest_ver}")
        backup_dir = os.path.join(LIVE_YTDLP_DIR, "pkg_old")

        try:
            dl_req = urllib.request.Request(wheel["url"], headers={"User-Agent": "ProVideoDownloader/yt-dlp-updater"})
            h = hashlib.sha256()
            with urllib.request.urlopen(dl_req, timeout=90) as resp, open(tmp_whl, "wb") as out:
                while True:
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    h.update(chunk)
                    out.write(chunk)

            if expected_sha and h.hexdigest().lower() != expected_sha:
                raise RuntimeError("SHA256 mismatch for yt-dlp wheel")

            shutil.rmtree(stage_dir, ignore_errors=True)
            os.makedirs(stage_dir, exist_ok=True)
            with zipfile.ZipFile(tmp_whl, "r") as zf:
                for member in zf.namelist():
                    if member.startswith("yt_dlp/") and ".." not in member:
                        zf.extract(member, stage_dir)

            staged_ver = _read_version_from_file(os.path.join(stage_dir, "yt_dlp", "version.py"))
            if not staged_ver:
                raise RuntimeError("Extracted yt-dlp wheel missing version.py")

            shutil.rmtree(backup_dir, ignore_errors=True)
            if os.path.isdir(LIVE_YTDLP_PKG):
                os.replace(LIVE_YTDLP_PKG, backup_dir)
            os.replace(stage_dir, LIVE_YTDLP_PKG)
            shutil.rmtree(backup_dir, ignore_errors=True)

            meta["live_version"] = staged_ver
            meta["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            _save_meta(meta)
            return True, staged_ver
        finally:
            try:
                if os.path.exists(tmp_whl):
                    os.remove(tmp_whl)
            except Exception:
                pass
            shutil.rmtree(stage_dir, ignore_errors=True)
    except Exception as e:
        return False, f"err:{str(e)[:120]}"
    finally:
        _YTDLP_UPDATE_LOCK.release()


def check_and_update_ytdlp_async(on_updated=None, force=False):
    def _worker():
        ok, ver = check_and_update_ytdlp(force=force)
        if ok and on_updated:
            try:
                on_updated(ver)
            except Exception:
                pass

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t


def _prepend_to_path(folder):
    if not folder or not os.path.isdir(folder):
        return
    cur = os.environ.get("PATH", "")
    parts = [p for p in cur.split(os.pathsep) if p]
    norm = os.path.normcase(os.path.abspath(folder))
    if not any(os.path.normcase(os.path.abspath(p)) == norm for p in parts):
        os.environ["PATH"] = folder + os.pathsep + cur


def find_ffmpeg():
    """Locate ffmpeg executable from PATH, app folder, or DATA_DIR/bin."""
    in_path = shutil.which("ffmpeg")
    if in_path and os.path.isfile(in_path):
        return in_path
    candidates = [
        os.path.join(BIN_DIR, "ffmpeg.exe"),
        os.path.join(APP_DIR, "ffmpeg.exe"),
        os.path.join(APP_DIR, "bin", "ffmpeg.exe"),
        resource_path(os.path.join("bin", "ffmpeg.exe")),
    ]
    for cand in candidates:
        if cand and os.path.isfile(cand) and os.path.getsize(cand) > 100_000:
            _prepend_to_path(os.path.dirname(cand))
            return cand
    return None


def has_ffmpeg():
    return find_ffmpeg() is not None


_FFMPEG_DL_LOCK = threading.Lock()
_FFMPEG_DL_ATTEMPTED = False


def ensure_ffmpeg_async(on_ready=None):
    """On clean PCs without FFmpeg, fetch official static ffmpeg.exe from PyPI imageio-ffmpeg wheel."""
    global _FFMPEG_DL_ATTEMPTED
    existing = find_ffmpeg()
    if existing:
        return None
    if _FFMPEG_DL_ATTEMPTED:
        return None
    _FFMPEG_DL_ATTEMPTED = True

    def _worker():
        if not _FFMPEG_DL_LOCK.acquire(blocking=False):
            return
        try:
            if find_ffmpeg():
                return
            os.makedirs(BIN_DIR, exist_ok=True)
            req = urllib.request.Request(
                "https://pypi.org/pypi/imageio-ffmpeg/json",
                headers={"User-Agent": "ProVideoDownloader/ffmpeg-bootstrap", "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                info = json.loads(resp.read().decode("utf-8", errors="replace"))
            wheel = None
            for entry in info.get("urls") or []:
                fn = str(entry.get("filename") or "").lower()
                if entry.get("packagetype") == "bdist_wheel" and "win_amd64" in fn:
                    wheel = entry
                    break
            if not wheel or not wheel.get("url"):
                return
            expected_sha = ((wheel.get("digests") or {}).get("sha256") or "").lower().strip()
            tmp_whl = os.path.join(BIN_DIR, "imageio_ffmpeg.whl.part")
            tmp_exe = os.path.join(BIN_DIR, "ffmpeg.exe.part")
            target_exe = os.path.join(BIN_DIR, "ffmpeg.exe")
            try:
                dl_req = urllib.request.Request(wheel["url"], headers={"User-Agent": "ProVideoDownloader/ffmpeg-bootstrap"})
                h = hashlib.sha256()
                with urllib.request.urlopen(dl_req, timeout=180) as resp, open(tmp_whl, "wb") as out:
                    while True:
                        chunk = resp.read(512 * 1024)
                        if not chunk:
                            break
                        h.update(chunk)
                        out.write(chunk)
                if expected_sha and h.hexdigest().lower() != expected_sha:
                    raise RuntimeError("SHA256 mismatch for imageio-ffmpeg wheel")
                with zipfile.ZipFile(tmp_whl, "r") as zf:
                    exe_member = next(
                        (m for m in zf.namelist() if m.lower().endswith(".exe") and "ffmpeg" in os.path.basename(m).lower()),
                        None,
                    )
                    if not exe_member:
                        raise RuntimeError("No ffmpeg binary in wheel")
                    with zf.open(exe_member) as src_f, open(tmp_exe, "wb") as dst_f:
                        shutil.copyfileobj(src_f, dst_f, length=512 * 1024)
                if os.path.getsize(tmp_exe) < 1_000_000:
                    raise RuntimeError("Extracted ffmpeg.exe too small")
                os.replace(tmp_exe, target_exe)
                _prepend_to_path(BIN_DIR)
                if on_ready:
                    on_ready(target_exe)
            finally:
                for p in (tmp_whl, tmp_exe):
                    try:
                        if os.path.exists(p):
                            os.remove(p)
                    except Exception:
                        pass
        except Exception:
            pass
        finally:
            _FFMPEG_DL_LOCK.release()

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t


def find_qjs():
    """Locate bundled or installed QuickJS-ng (qjs.exe) binary."""
    candidates = [
        resource_path(os.path.join("bin", "qjs.exe")),
        os.path.join(APP_DIR, "bin", "qjs.exe"),
        os.path.join(APP_DIR, "qjs.exe"),
        os.path.join(BIN_DIR, "qjs.exe"),
        shutil.which("qjs"),
        shutil.which("quickjs"),
    ]
    for cand in candidates:
        if cand and os.path.isfile(cand) and os.path.getsize(cand) > 100_000:
            return cand
    return None


def find_js_runtimes():
    """Return yt-dlp js_runtimes mapping: prefer deno/node/bun if installed, always include bundled quickjs."""
    runtimes = {}
    deno = shutil.which("deno")
    if deno:
        runtimes["deno"] = {"path": deno}
    node = shutil.which("node")
    if node:
        runtimes["node"] = {"path": node}
    bun = shutil.which("bun")
    if bun:
        runtimes["bun"] = {"path": bun}
    qjs = find_qjs()
    if qjs:
        runtimes["quickjs"] = {"path": qjs}
    return runtimes


def detect_platform(value, info=None):
    hay = f"{value or ''} {info.get('extractor', '') if info else ''} {info.get('extractor_key', '') if info else ''}".lower()
    for needles, name in PLATFORM_HINTS:
        if any(n in hay for n in needles):
            return name
    if info:
        extractor = info.get("extractor_key") or info.get("extractor")
        if extractor:
            return str(extractor).split(":")[0]
    return "yt-dlp"


def platform_headers(platform):
    headers = {"User-Agent": DEFAULT_UA}
    referer = PLATFORM_REFERERS.get(platform)
    if referer:
        headers["Referer"] = referer
        headers["Origin"] = referer.rstrip("/")
    if platform in CN_PLATFORMS:
        headers["Accept-Language"] = "zh-CN,zh;q=0.9,en;q=0.8,vi;q=0.7"
    else:
        headers["Accept-Language"] = "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7"
    return headers


_RUNNING_BROWSERS_CACHE = (0.0, set())


def running_browsers(ttl=5.0):
    """Detect currently running browsers with short TTL so closing Chrome works without restarting app."""
    global _RUNNING_BROWSERS_CACHE
    ts, cached = _RUNNING_BROWSERS_CACHE
    now = time.time()
    if (now - ts) < ttl:
        return set(cached)
    found = set()
    try:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        out = subprocess.run(
            ["tasklist", "/fo", "csv", "/nh"],
            capture_output=True, text=True, timeout=8,
            startupinfo=si, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.lower()
        for proc, name in (
            ("chrome.exe", "chrome"), ("msedge.exe", "edge"),
            ("brave.exe", "brave"), ("opera.exe", "opera"),
            ("vivaldi.exe", "vivaldi"), ("firefox.exe", "firefox"),
        ):
            if proc in out:
                found.add(name)
    except Exception:
        pass
    _RUNNING_BROWSERS_CACHE = (now, found)
    return set(found)


def browser_profile_dirs(browser):
    if browser == "chrome":
        root = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "User Data")
    elif browser == "edge":
        root = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Edge", "User Data")
    else:
        return []
    if not os.path.isdir(root):
        return []
    profiles = []
    try:
        names = os.listdir(root)
    except Exception:
        return []
    for name in names:
        path = os.path.join(root, name)
        if not os.path.isdir(path):
            continue
        if name != "Default" and not name.startswith("Profile "):
            continue
        cookie_paths = [
            os.path.join(path, "Network", "Cookies"),
            os.path.join(path, "Cookies"),
        ]
        if any(os.path.exists(p) for p in cookie_paths):
            try:
                mtime = max(os.path.getmtime(p) for p in cookie_paths if os.path.exists(p))
            except Exception:
                mtime = 0
            profiles.append((mtime, name))
    profiles.sort(reverse=True)
    return [name for _, name in profiles]


def order_specs_by_availability(specs):
    try:
        busy = running_browsers()
        free = [sp for sp in specs if sp[0] not in busy]
        locked = [sp for sp in specs if sp[0] in busy]
        return free + locked
    except Exception:
        return specs


def cookie_search_dirs():
    home = os.path.expanduser("~")
    return [
        DATA_DIR,
        APP_DIR,
        os.path.join(home, "Downloads"),
        os.path.join(home, "Pictures"),
        os.path.join(home, "Desktop"),
    ]


def platform_cookie_files(platform):
    slug = PLATFORM_SLUGS.get(platform, "")
    names = []
    if slug:
        names += [f"{slug}_cookies.txt", f"cookies_{slug}.txt"]
    names.append("cookies.txt")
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
            except Exception:
                pass
    return files


def is_cookie_error(msg):
    low = (msg or "").lower()
    return any(
        k in low
        for k in (
            "dpapi", "could not copy", "cookie database",
            "failed to decrypt", "unsupported platform", "could not find",
        )
    )


def is_bot_challenge_error(msg):
    low = (msg or "").lower()
    return any(
        k in low
        for k in (
            "sign in to confirm", "you're not a bot", "not a bot",
            "confirm your age", "age-restricted", "http error 403",
            "login required", "cookies-from-browser", "--cookies",
        )
    )


def is_extractor_stale_error(msg):
    low = (msg or "").lower()
    return any(
        k in low
        for k in (
            "addonDisposeCallback".lower(),
            "signature solving failed",
            "n challenge solving failed",
            "unable to extract",
            "the page needs to be reloaded",
            "requested format is not available",
        )
    )


_TIKWM_LOCK = threading.Lock()
_TIKWM_LAST = [0.0]


def tikwm_info(url):
    """Fallback resolver for TikTok/Douyin: HD watermark-free link without cookies."""
    for api in ("https://www.tikwm.com/api/", "https://tikwm.com/api/"):
        try:
            with _TIKWM_LOCK:
                wait = 1.3 - (time.time() - _TIKWM_LAST[0])
                if wait > 0:
                    time.sleep(wait)
                _TIKWM_LAST[0] = time.time()
            body = urllib.parse.urlencode({"url": url, "hd": "1"}).encode("utf-8")
            req = urllib.request.Request(
                api,
                data=body,
                headers={
                    "User-Agent": DEFAULT_UA,
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json",
                },
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read().decode("utf-8", errors="replace"))
            if payload.get("code") != 0:
                continue
            data = payload.get("data") or {}
            direct_url = data.get("hdplay") or data.get("play") or data.get("wmplay")
            if not direct_url:
                continue
            if direct_url.startswith("/"):
                direct_url = "https://www.tikwm.com" + direct_url
            vid = str(data.get("id") or "")
            title = (data.get("title") or "").splitlines()[0][:120] or f"tiktok_{vid}"
            author = data.get("author") or {}
            return {
                "id": vid,
                "title": title,
                "fulltitle": title,
                "uploader": (author.get("unique_id") if isinstance(author, dict) else "") or "tikwm",
                "direct_url": direct_url,
                "source": "tikwm",
            }
        except Exception:
            continue
    return None


def download_binary(url, path, referer=None, timeout=45):
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    headers = {
        "User-Agent": DEFAULT_UA,
        "Accept": "*/*",
    }
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp, open(path, "wb") as f:
        shutil.copyfileobj(resp, f, length=512 * 1024)


def common_ytdlp_opts(platform=None, extra=None):
    """Build hardened base yt-dlp options with JS runtimes, FFmpeg location, and clean output."""
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "retries": 12,
        "fragment_retries": 12,
        "concurrent_fragment_downloads": 8,
        "http_chunk_size": 10485760,
        "socket_timeout": 45,
        "noprogress": True,
        "color": {"stdout": "never", "stderr": "never"},
        "remote_components": ["ejs:github"],
        "http_headers": platform_headers(platform) if platform else {"User-Agent": DEFAULT_UA},
    }
    js_rt = find_js_runtimes()
    if js_rt:
        opts["js_runtimes"] = js_rt
    ff = find_ffmpeg()
    if ff:
        opts["ffmpeg_location"] = os.path.dirname(ff)
    if extra:
        for k, v in extra.items():
            if k == "extractor_args" and isinstance(v, dict):
                merged = dict(opts.get("extractor_args") or {})
                merged.update(v)
                opts["extractor_args"] = merged
            elif k == "http_headers" and isinstance(v, dict):
                merged_h = dict(opts.get("http_headers") or {})
                merged_h.update(v)
                opts["http_headers"] = merged_h
            else:
                opts[k] = v
    return opts


def resolve_downloaded_file(ydl, info, tmp_template, prefer_ext=None):
    """Reliably find the real output file after yt-dlp download + FFmpeg merge/postprocessing."""
    candidates = []
    if isinstance(info, dict):
        for rd in info.get("requested_downloads") or []:
            if isinstance(rd, dict):
                fp = rd.get("filepath") or rd.get("_filename")
                if fp:
                    candidates.append(fp)
        for key in ("filepath", "_filename"):
            fp = info.get(key)
            if fp:
                candidates.append(fp)
    if ydl is not None and info is not None:
        try:
            candidates.append(ydl.prepare_filename(info))
        except Exception:
            pass

    expanded = []
    seen = set()

    def _add(p):
        if not p:
            return
        key = os.path.normcase(p)
        if key not in seen:
            seen.add(key)
            expanded.append(p)

    for p in candidates:
        stem = os.path.splitext(p)[0]
        if prefer_ext:
            _add(stem + prefer_ext)
        _add(p)
        for ext in (".mp4", ".mp3", ".m4a", ".mkv", ".webm", ".mov"):
            _add(stem + ext)

    for p in expanded:
        if os.path.isfile(p) and os.path.getsize(p) > 0:
            return p

    # Fallback: scan prefix matching tmp_template before %(ext)s
    if tmp_template and "%(ext)s" in tmp_template:
        prefix = tmp_template.split("%(ext)s", 1)[0]
        matches = [
            f for f in glob.glob(glob.escape(prefix) + "*")
            if os.path.isfile(f)
            and os.path.getsize(f) > 0
            and not f.lower().endswith((".part", ".ytdl", ".temp"))
        ]
        if matches:
            if prefer_ext:
                pref = [f for f in matches if f.lower().endswith(prefer_ext.lower())]
                if pref:
                    return max(pref, key=os.path.getsize)
            return max(matches, key=os.path.getsize)
    return None


def safe_content_disposition(filename, disposition="inline"):
    """Return an ASCII-safe RFC 5987 Content-Disposition value that never raises UnicodeEncodeError."""
    raw = os.path.basename(str(filename or "media.mp4")).replace("\r", "").replace("\n", "")
    stem, ext = os.path.splitext(raw)
    ascii_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-") or "media"
    ascii_ext = re.sub(r"[^A-Za-z0-9.]+", "", ext) or ".mp4"
    ascii_name = f"{ascii_stem[:80]}{ascii_ext[:12]}"
    utf8_quoted = urllib.parse.quote(raw, safe="")
    return f'{disposition}; filename="{ascii_name}"; filename*=UTF-8\'\'{utf8_quoted}'
