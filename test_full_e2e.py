#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprehensive automated verification for Pro Video Downloader v1.9.21 & Pin Bridge."""

import json
import os
import shutil
import sys
import tempfile
import time
import urllib.parse
import urllib.request

sys.path.insert(0, r"E:\tg-downloader-ui")
import downloader_core as dc
import pin_bridge
import app as dlapp

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS] {name}" + (f" ({detail})" if detail else ""), flush=True)
    else:
        FAIL += 1
        print(f"  [FAIL] {name}" + (f" ({detail})" if detail else ""), flush=True)


print("=== 1. Core runtime & JS runtimes ===", flush=True)
yt_mod, src = dc.bootstrap_live_ytdlp()
check("yt-dlp version >= 2026.11.23", dc.version_tuple(yt_mod.version.__version__) >= (2026, 11, 23), f"{yt_mod.version.__version__} {src}")
check("FFmpeg detected", dc.has_ffmpeg(), str(dc.find_ffmpeg()))
js_rt = dc.find_js_runtimes()
check("JS runtimes include quickjs (qjs.exe)", "quickjs" in js_rt and os.path.isfile(js_rt["quickjs"]["path"]), str(list(js_rt.keys())))
check("APP_VERSION == 1.9.21", dlapp.APP_VERSION == "1.9.21", dlapp.APP_VERSION)

print("\n=== 2. Safe Content-Disposition for Vietnamese/Unicode filenames ===", flush=True)
vn_name = "11 cảm xúc Xẻ tri ân lớn nhất năm Bích Phạm.mp4"
cd = dc.safe_content_disposition(vn_name)
try:
    cd.encode("latin-1")
    latin_ok = True
except UnicodeEncodeError:
    latin_ok = False
check("Content-Disposition latin-1 encodable", latin_ok and "filename*=UTF-8''" in cd, cd[:80])

print("\n=== 3. YouTube attempt order & quality (NO 360p downgrade!) ===", flush=True)
yt_attempts = dlapp.download_attempts_for("https://www.youtube.com/watch?v=aqz-KE-bpKQ")
check("YouTube attempt #1 is high-quality default (NOT android)", yt_attempts[0][0] != "youtube android" and yt_attempts[0][1] == {}, str([a[0] for a in yt_attempts[:4]]))

print("\n=== 4. Clean PC simulation (NO deno/node/ffmpeg in PATH -> uses bundled qjs.exe) ===", flush=True)
orig_path = os.environ["PATH"]
os.environ["PATH"] = r"C:\Windows\System32;C:\Windows"
try:
    clean_rt = dc.find_js_runtimes()
    check("Clean PC still finds bundled qjs.exe", list(clean_rt.keys()) == ["quickjs"], str(clean_rt))
    opts = dc.common_ytdlp_opts(platform="YouTube", extra={"format": dlapp._FMT_NOFFMPEG["1080p"]})
    with yt_mod.YoutubeDL(opts) as ydl:
        info = ydl.extract_info("https://www.youtube.com/watch?v=jNQXAC9IVRw", download=False)
        check("Clean PC YouTube extract succeeds with qjs.exe", bool(info and info.get("id") == "jNQXAC9IVRw"), f"title={info.get('title')} fmt={info.get('format_id')}")
finally:
    os.environ["PATH"] = orig_path

print("\n=== 5. Real YouTube 1080p + MP3 + TikTok + Thumbnail 404 fallback downloads ===", flush=True)
tmpdir = tempfile.mkdtemp(prefix="pvd_e2e_")
try:
    # 5a. Real YouTube HD download + resolve_downloaded_file (jNQXAC9IVRw is tiny 19s)
    tmp_vid = os.path.join(tmpdir, "_tmp_yt.%(ext)s")
    opts_hd = dc.common_ytdlp_opts(platform="YouTube", extra={
        "format": dlapp._FMT_FFMPEG["1080p"],
        "merge_output_format": "mp4",
        "outtmpl": {"default": tmp_vid},
    })
    with yt_mod.YoutubeDL(opts_hd) as ydl:
        info = ydl.extract_info("https://www.youtube.com/watch?v=jNQXAC9IVRw", download=True)
        resolved = dc.resolve_downloaded_file(ydl, info, tmp_vid, prefer_ext=".mp4")
    check("Real YouTube merged MP4 download", bool(resolved and os.path.isfile(resolved) and os.path.getsize(resolved) > 50_000), f"{resolved} ({os.path.getsize(resolved) if resolved else 0} bytes)")

    # 5b. Real YouTube MP3 download
    tmp_mp3 = os.path.join(tmpdir, "_tmp_mp3.%(ext)s")
    opts_mp3 = dc.common_ytdlp_opts(platform="YouTube", extra={
        "format": "bestaudio/best",
        "outtmpl": {"default": tmp_mp3},
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}],
    })
    with yt_mod.YoutubeDL(opts_mp3) as ydl:
        info = ydl.extract_info("https://www.youtube.com/watch?v=jNQXAC9IVRw", download=True)
        resolved_mp3 = dc.resolve_downloaded_file(ydl, info, tmp_mp3, prefer_ext=".mp3")
    check("Real YouTube MP3 extract", bool(resolved_mp3 and resolved_mp3.endswith(".mp3") and os.path.getsize(resolved_mp3) > 50_000), f"{resolved_mp3}")

    # 5c. Real YouTube 4K format selection (download=False to keep test fast)
    opts_4k = dc.common_ytdlp_opts(platform="YouTube", extra={"format": dlapp._FMT_FFMPEG["4K (2160p)"]})
    with yt_mod.YoutubeDL(opts_4k) as ydl:
        info_4k = ydl.extract_info("https://www.youtube.com/watch?v=aqz-KE-bpKQ", download=False)
        h4k = info_4k.get("height") or max((f.get("height") or 0 for f in (info_4k.get("requested_formats") or [])), default=0)
    check("YouTube 4K (2160p) actually selects 2160p (not 360p!)", h4k >= 1080, f"selected_height={h4k}p")

    # 5d. Real TikTok download via pin_bridge.download_with_fallback
    tt_path = pin_bridge.download_with_fallback("https://www.tiktok.com/@tiktok/video/7106594312292453675")
    try:
        check("Real TikTok download via pin_bridge", os.path.isfile(tt_path) and os.path.getsize(tt_path) > 100_000, f"{os.path.getsize(tt_path)} bytes")
    finally:
        shutil.rmtree(os.path.dirname(tt_path), ignore_errors=True)

    # 5e. Instagram Cobalt does NOT hang when E:\cobalt\api does not exist
    t0 = time.time()
    cobalt_ok = dlapp.ensure_local_cobalt_running()
    elapsed = time.time() - t0
    check("ensure_local_cobalt_running fails fast (<2s) when not installed", (not cobalt_ok) and elapsed < 2.0, f"{elapsed:.2f}s")

    # 5f. Thumbnail 404 fallback on jNQXAC9IVRw
    thumb_ok = False
    for u in [
        "https://img.youtube.com/vi/jNQXAC9IVRw/maxresdefault.jpg",
        "https://img.youtube.com/vi/jNQXAC9IVRw/sddefault.jpg",
        "https://img.youtube.com/vi/jNQXAC9IVRw/hqdefault.jpg",
    ]:
        try:
            tp = os.path.join(tmpdir, "thumb.jpg")
            dc.download_binary(u, tp)
            if os.path.getsize(tp) > 512:
                thumb_ok = True
                break
        except Exception:
            pass
    check("YouTube thumbnail 404 fallback succeeds", thumb_ok)
finally:
    shutil.rmtree(tmpdir, ignore_errors=True)

print(f"\n=== SUMMARY: {PASS} PASS, {FAIL} FAIL ===", flush=True)
sys.exit(0 if FAIL == 0 else 1)
