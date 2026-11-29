#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pin_bridge.py: Localhost bridge for Pinterest AutoPost (ports 8765, 8766, 8767).

Chrome extensions cannot invoke yt-dlp directly. This localhost HTTP server
receives a video URL or local file path, downloads remote videos to a temp
folder using yt-dlp (or tikwm fallback) + ffmpeg, streams the file back to
the extension, and cleans up temp files immediately.

Run:  python pin_bridge.py
Test: http://127.0.0.1:8765/health
      http://127.0.0.1:8765/download?url=<video_url>
"""

import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

# Force UTF-8 on Windows console
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

import downloader_core as dc

yt_dlp, YTDLP_SOURCE = dc.bootstrap_live_ytdlp()

HOST = "127.0.0.1"
PORTS = [8765, 8766, 8767]  # NV-1160: fall back to 8766/8767 if 8765 is busy by another app
PORT = PORTS[0]
HAS_FFMPEG = dc.has_ffmpeg()

COOKIE_BROWSERS = [
    b.strip()
    for b in os.environ.get("PINBRIDGE_COOKIES", "firefox,edge,chrome").split(",")
    if b.strip()
]

RETRYABLE_HINTS = (
    "not a bot",
    "sign in to confirm",
    "--cookies",
    "http error 403",
    "http error 429",
    "age-restricted",
    "confirm your age",
    "login required",
    "requested format is not available",
    "the page needs to be reloaded",
    "signature solving failed",
    "n challenge solving failed",
    "unable to extract",
    "empty media response",
)


def _video_format(has_ff: bool) -> str:
    if has_ff:
        # Prefer H.264/avc1 MP4 <= 1080p for maximum Pinterest compatibility, then fallback smoothly
        return (
            "bestvideo[ext=mp4][vcodec^=avc1][height<=1080]+bestaudio[ext=m4a]/"
            "bestvideo[ext=mp4][height<=1080]+bestaudio[ext=m4a]/"
            "bestvideo[height<=1080]+bestaudio/"
            "best[ext=mp4][height<=1080]/best[ext=mp4]/best"
        )
    return "best[ext=mp4][height<=1080]/best[ext=mp4]/best"


def _cookie_spec(name: str):
    """"firefox" -> ("firefox",); "chrome:Profile 13" -> ("chrome", "Profile 13", None, None)"""
    if ":" in name:
        browser, profile = name.split(":", 1)
        return (browser.strip(), profile.strip(), None, None)
    return (name,)


def download_to_temp(url: str, cookies_from=None, cookiefile=None, extra_opts=None) -> str:
    """Download video into an isolated temp folder and return the local file path."""
    tmpdir = tempfile.mkdtemp(prefix="pinbridge_")
    outtmpl = os.path.join(tmpdir, "%(id)s.%(ext)s")
    has_ff = dc.has_ffmpeg()
    platform = dc.detect_platform(url)

    merged_extra = {
        "format": _video_format(has_ff),
        "outtmpl": {"default": outtmpl},
        "retries": 8,
        "fragment_retries": 8,
        "socket_timeout": 35,
    }
    if has_ff:
        merged_extra["merge_output_format"] = "mp4"
    if cookiefile:
        merged_extra["cookiefile"] = cookiefile
    if cookies_from:
        merged_extra["cookiesfrombrowser"] = (
            cookies_from if isinstance(cookies_from, tuple) else _cookie_spec(cookies_from)
        )
    if extra_opts:
        merged_extra.update(extra_opts)

    ydl_opts = dc.common_ytdlp_opts(platform=platform, extra=merged_extra)

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            path = dc.resolve_downloaded_file(ydl, info, outtmpl, prefer_ext=".mp4" if has_ff else None)
            if not path:
                files = [
                    os.path.join(tmpdir, f)
                    for f in os.listdir(tmpdir)
                    if os.path.isfile(os.path.join(tmpdir, f))
                    and not f.lower().endswith((".part", ".ytdl", ".temp"))
                ]
                if not files:
                    raise RuntimeError("Khong tim thay file sau khi tai")
                path = max(files, key=os.path.getsize)
        return path
    except Exception:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise


def _download_tikwm_to_temp(url: str, platform: str) -> str:
    info = dc.tikwm_info(url)
    direct_url = (info or {}).get("direct_url")
    if not direct_url:
        raise RuntimeError("tikwm khong tra ve link video")
    tmpdir = tempfile.mkdtemp(prefix="pinbridge_tw_")
    out_path = os.path.join(tmpdir, f"{info.get('id') or 'tiktok'}.mp4")
    try:
        dc.download_binary(direct_url, out_path, referer=dc.PLATFORM_REFERERS.get(platform), timeout=45)
        if not os.path.isfile(out_path) or os.path.getsize(out_path) < 1024:
            raise RuntimeError("File tikwm tai ve bi rong")
        return out_path
    except Exception:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise


def download_with_fallback(url: str) -> str:
    """Multi-stage download: default -> platform fallbacks -> cookie files -> browser cookies."""
    platform = dc.detect_platform(url)
    errors = []

    # 1. Default yt-dlp (no cookie, with JS runtimes + ejs)
    try:
        return download_to_temp(url)
    except Exception as first_err:
        first_msg = dc.strip_ansi(str(first_err)).splitlines()[0][:160]
        errors.append(f"default: {first_msg}")
        if dc.is_extractor_stale_error(first_msg):
            dc.check_and_update_ytdlp_async(force=True)
        low = first_msg.lower()
        should_retry = any(h in low for h in RETRYABLE_HINTS) or platform in ("YouTube", "TikTok", "Douyin")
        if not should_retry:
            raise

    # 2. Platform-specific fallbacks (no cookies needed)
    if platform == "YouTube":
        for label, ea, fmt in (
            ("yt-android_vr", {"youtube": {"player_client": ["android_vr"]}}, "best[ext=mp4]/best"),
            ("yt-android", {"youtube": {"player_client": ["android"]}}, "best[ext=mp4]/best"),
        ):
            try:
                return download_to_temp(url, extra_opts={"extractor_args": ea, "format": fmt})
            except Exception as e:
                errors.append(f"{label}: {dc.strip_ansi(str(e)).splitlines()[0][:120]}")
    elif platform in ("TikTok", "Douyin"):
        try:
            return _download_tikwm_to_temp(url, platform)
        except Exception as e:
            errors.append(f"tikwm: {str(e).splitlines()[0][:120]}")

    # 3. User-imported cookie files (~/.pro_video_downloader/<slug>_cookies.txt, cookies.txt)
    for cfile in dc.platform_cookie_files(platform):
        try:
            extra = {"extractor_args": {"youtube": {"player_client": ["web"]}}} if platform == "YouTube" else None
            return download_to_temp(url, cookiefile=cfile, extra_opts=extra)
        except Exception as e:
            errors.append(f"file:{os.path.basename(cfile)}: {dc.strip_ansi(str(e)).splitlines()[0][:120]}")

    # 4. Browser cookies (non-running browsers tried first to avoid Windows Chrome DB lock)
    specs = dc.order_specs_by_availability([_cookie_spec(b) for b in COOKIE_BROWSERS])
    failed_browsers = set()
    for spec in specs:
        bname = spec[0]
        if bname in failed_browsers:
            continue
        try:
            extra = {"extractor_args": {"youtube": {"player_client": ["web"]}}} if platform == "YouTube" else None
            path = download_to_temp(url, cookies_from=spec, extra_opts=extra)
            print(f"[cookie] dung cookie {bname} de qua chan: {url}")
            return path
        except Exception as e:
            em = dc.strip_ansi(str(e)).splitlines()[0][:120]
            if dc.is_cookie_error(em):
                failed_browsers.add(bname)
            errors.append(f"{bname}: {em}")

    raise RuntimeError(" | ".join(errors[:5]))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        # Required by Chrome Private Network Access when https pages fetch localhost
        self.send_header("Access-Control-Allow-Private-Network", "true")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        route = parsed.path

        if route in ("/", "/health"):
            ff_ok = dc.has_ffmpeg()
            global HAS_FFMPEG
            HAS_FFMPEG = ff_ok
            body = json.dumps(
                {
                    "ok": True,
                    "ffmpeg": ff_ok,
                    "port": PORT,
                    "cookies": COOKIE_BROWSERS,
                    "yt_dlp": getattr(getattr(yt_dlp, "version", None), "__version__", ""),
                    "yt_dlp_source": YTDLP_SOURCE,
                    "js_runtimes": list(dc.find_js_runtimes().keys()),
                }
            ).encode("utf-8")
            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if route in ("/local_images", "/local_media", "/local_videos"):
            qs = parse_qs(parsed.query)
            target_dir = unquote((qs.get("dir") or [""])[0]).strip()
            if not target_dir or not os.path.isdir(target_dir):
                cfg_path = os.path.join(dc.DATA_DIR, "config.json")
                if os.path.isfile(cfg_path):
                    try:
                        with open(cfg_path, "r", encoding="utf-8") as cf:
                            cdata = json.load(cf)
                            if cdata.get("download_path") and os.path.isdir(cdata["download_path"]):
                                target_dir = cdata["download_path"]
                    except Exception:
                        pass
                if not target_dir or not os.path.isdir(target_dir):
                    if route == "/local_images":
                        pic_dir = os.path.join(os.path.expanduser("~"), "Pictures")
                        target_dir = pic_dir if os.path.isdir(pic_dir) else os.path.join(os.path.expanduser("~"), "Downloads")
                    else:
                        target_dir = os.path.join(os.path.expanduser("~"), "Downloads")

            media_items = []
            img_exts = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")
            vid_exts = (".mp4", ".mov", ".m4v", ".webm")

            allowed_exts = (
                vid_exts
                if route == "/local_videos"
                else (img_exts if route == "/local_images" else (img_exts + vid_exts))
            )

            if os.path.isdir(target_dir):
                try:
                    entries = os.listdir(target_dir)
                except Exception:
                    entries = []
                for f in entries:
                    f_lower = f.lower()
                    if f_lower.endswith(allowed_exts):
                        fpath = os.path.join(target_dir, f)
                        if os.path.isfile(fpath):
                            try:
                                st = os.stat(fpath)
                                is_img = f_lower.endswith(img_exts)
                                media_items.append(
                                    {
                                        "name": f,
                                        "path": fpath,
                                        "size": st.st_size,
                                        "mtime": int(st.st_mtime * 1000),
                                        "type": "image" if is_img else "video",
                                        "url": f"http://{HOST}:{PORT}/download?url={urllib.parse.quote(fpath, safe='')}",
                                    }
                                )
                            except Exception:
                                pass
                media_items.sort(key=lambda x: x["mtime"], reverse=True)

            res_key = "images" if route == "/local_images" else ("videos" if route == "/local_videos" else "items")
            resp_payload = {
                "ok": True,
                "dir": target_dir,
                res_key: media_items[:100],
                "items": media_items[:100],
                "videos": [m for m in media_items if m["type"] == "video"][:100],
                "images": [m for m in media_items if m["type"] == "image"][:100],
            }
            body = json.dumps(resp_payload, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if route == "/fetch":
            qs = parse_qs(parsed.query)
            url = unquote((qs.get("url") or [""])[0]).strip()
            if not url:
                self._json_error(400, "Thieu tham so ?url=")
                return
            headers_sent = False
            try:
                req = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": dc.DEFAULT_UA,
                        "Accept": "image/*,*/*",
                    },
                )
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = r.read()
                    ctype = r.headers.get("Content-Type", "image/jpeg")
                self.send_response(200)
                self._cors()
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                headers_sent = True
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
            except Exception as e:
                if not headers_sent:
                    try:
                        self._json_error(502, str(e)[:200])
                    except Exception:
                        pass
            return

        if route == "/download":
            qs = parse_qs(parsed.query)
            url = unquote((qs.get("url") or [""])[0]).strip()
            if not url:
                self._json_error(400, "Thieu tham so ?url=")
                return

            local_cand = url
            if local_cand.startswith("file:///"):
                local_cand = local_cand[8:]
            elif local_cand.startswith("file://"):
                local_cand = local_cand[7:]
            local_cand = os.path.normpath(local_cand)

            is_local = os.path.isfile(local_cand)
            tmp_path = None
            headers_sent = False
            try:
                if is_local:
                    file_to_send = local_cand
                else:
                    tmp_path = download_with_fallback(url)
                    file_to_send = tmp_path

                size = os.path.getsize(file_to_send)
                fname = os.path.basename(file_to_send)
                ext = os.path.splitext(file_to_send)[1].lower()
                content_types = {
                    ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg",
                    ".png": "image/png",
                    ".webp": "image/webp",
                    ".gif": "image/gif",
                    ".bmp": "image/bmp",
                    ".mp4": "video/mp4",
                    ".webm": "video/webm",
                    ".mov": "video/quicktime",
                    ".m4v": "video/mp4",
                    ".mp3": "audio/mpeg",
                }
                ctype = content_types.get(ext, "video/mp4")
                # Build RFC 5987 ASCII-safe Content-Disposition BEFORE sending any response headers
                cd_header = dc.safe_content_disposition(fname, disposition="inline")

                self.send_response(200)
                self._cors()
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(size))
                self.send_header("Content-Disposition", cd_header)
                self.end_headers()
                headers_sent = True
                with open(file_to_send, "rb") as f:
                    shutil.copyfileobj(f, self.wfile, length=1024 * 1024)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
            except Exception as e:
                if not headers_sent:
                    try:
                        self._json_error(500, dc.strip_ansi(str(e)).split("\n")[0][:240])
                    except Exception:
                        pass
            finally:
                if tmp_path:
                    folder = os.path.dirname(tmp_path)
                    shutil.rmtree(folder, ignore_errors=True)
            return

        self._json_error(404, "Khong co route nay")

    def _json_error(self, code, msg):
        body = json.dumps({"ok": False, "error": msg}, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class ExclusiveServer(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True
    request_queue_size = 32

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        exc_type = sys.exc_info()[0]
        if exc_type in (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
            return
        super().handle_error(request, client_address)


def _la_pin_bridge_that(port, timeout=1.5):
    """Check whether port already runs a real Pin Bridge: GET /health returns {ok:true, ffmpeg:...}."""
    try:
        with urllib.request.urlopen(f"http://{HOST}:{port}/health", timeout=timeout) as r:
            j = json.loads(r.read().decode("utf-8", "replace"))
        return isinstance(j, dict) and j.get("ok") is True and "ffmpeg" in j
    except Exception:
        return False


def khoi_dong_bridge(ports=None, log=print):
    """Bind sequentially across candidate ports. Returns (server, port):
    - bound successfully: (server, port), updates PORT.
    - real Pin Bridge already running on port: (None, port).
    - all ports busy by other apps: (None, 0).
    """
    global PORT
    for port in (ports or PORTS):
        try:
            server = ExclusiveServer((HOST, port), Handler)
        except OSError as e:
            if _la_pin_bridge_that(port):
                log(f"Pin Bridge da chay san o cong {port}")
                return None, port
            log(f"Cong {port} dang ban boi app khac ({e}), thu cong ke")
            continue
        PORT = port
        log(f"Pin Bridge chon cong {port}")
        return server, port
    log(f"Khong co cong trong trong {ports or PORTS}")
    return None, 0


def main():
    dc.ensure_ffmpeg_async()
    dc.check_and_update_ytdlp_async()
    server, port = khoi_dong_bridge()
    if server is None:
        return
    print(f"Pin Bridge dang chay: http://{HOST}:{PORT}")
    print(f"   yt-dlp: {getattr(getattr(yt_dlp, 'version', None), '__version__', '?')} ({YTDLP_SOURCE})")
    print(f"   ffmpeg: {'co' if dc.has_ffmpeg() else 'KHONG (dang tu tai nen)'}")
    print(f"   js_rt:  {list(dc.find_js_runtimes().keys())}")
    print(f"   Test:   http://{HOST}:{PORT}/health")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDa dung Pin Bridge.")
        server.shutdown()


if __name__ == "__main__":
    main()
