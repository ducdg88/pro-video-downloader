[🇻🇳 Tiếng Việt](README.md) · **🇬🇧 English**

# ⚡ Pro Video Downloader, by Hoàng Đức

> Download high quality videos from **YouTube, TikTok, Facebook, Instagram, Twitter/X** and **1000+ other platforms** in one click!

---

## 🎬 Video Tutorial

[![Watch the video tutorial](https://img.youtube.com/vi/Bqm_FlEB83A/maxresdefault.jpg)](https://youtu.be/Bqm_FlEB83A)

👉 **[Watch the tutorial on YouTube](https://youtu.be/Bqm_FlEB83A)** (in Vietnamese)

---

## 📥 Download & Install

### Option 1: Download the .exe (recommended)

1. Go to **[Releases](../../releases/latest)** or click **[Direct Download Latest](https://github.com/ducdg88/pro-video-downloader/releases/latest/download/Pro_VideoDownloader_HoangDuc.exe)**
2. Download **`Pro_VideoDownloader_HoangDuc.exe`**
3. Run it. **No install needed**, it runs directly!

> ⚠️ Windows SmartScreen may warn about an "Unknown Publisher". Click **"More info"** then **"Run anyway"**.

### Option 2: Run from source (for developers)

```bash
# Clone the repo
git clone https://github.com/ducdg88/pro-video-downloader.git
cd pro-video-downloader

# Install dependencies
pip install -r requirements.txt

# Run the app
python app.py
```

---

## ✨ Features

| Feature | Description |
|-----------|--------|
| ▶ **Download video** | Paste a link, pick a quality, download |
| ⏬ **Bulk download** | Paste many links at once and download them all |
| 📡 **Channel scan** | Scan every video of a YouTube channel/playlist and bulk download |
| 🖼 **Thumbnail download** | Download high quality thumbnails (single and bulk) |
| 🕓 **History** | Keeps download history, up to 500 videos |
| 📁 **Custom folder** | Choose where files are saved |
| 📊 **Global tracking** | Counts usage across all users (Google Sheet API) |
| 📈 **30 day chart** | Animated bar chart of the last 30 days |
| 🔄 **Auto update** | Checks for new versions on GitHub Releases |
| ☕ **Buy me a coffee QR** | Hover the coffee icon to show a bank transfer QR code |
| ⚡ **Turbo multi-thread** | 8 concurrent download threads, 15 retries, 10MB chunks |
| 🎵 **MP3 extraction** | Download audio only as MP3 (needs FFmpeg) |

---

## 🎯 Supported Quality

- 🏆 **Best**: picks the highest quality automatically
- 📺 **4K (2160p)**: Ultra HD
- 🖥 **2K (1440p)**: Quad HD
- 💻 **1080p**: Full HD
- 📱 **720p**: HD
- 📱 **480p**: SD
- 🎵 **Audio only (MP3)**: extract audio

---

## 🌐 Supported Platforms

YouTube • TikTok • Facebook • Instagram • Twitter/X • Reddit • Vimeo • Dailymotion • Bilibili • Twitch • SoundCloud and **1000+ other sites**

---

## 💡 System Requirements

- **OS:** Windows 10/11 (64-bit)
- **RAM:** 4 GB or more
- **Connection:** stable Internet
- **FFmpeg & JS Runtime**: Bundles **QuickJS-ng (`qjs.exe`)** and auto-bootstraps static **FFmpeg** in the background if not installed, enabling 1080p, 2K, 4K and MP3 out of the box on clean Windows PCs.

---

## 📞 Contact & Support

- 🌐 **Website:** [ducpt.com/autopin](https://ducpt.com/autopin)
- 💻 **Dev:** Hoàng Đức
- 📘 **Facebook:** [facebook.com/ducserving](https://www.facebook.com/ducserving)
- ☕ **Buy me a coffee:** scan the QR code in the app to support the author!

---

## 📋 Changelog

### v1.9.21 (2026-11-29)
- 🔥 **Permanent YouTube extraction fix for all Windows PCs** (upgraded `yt-dlp` to `2026.11.23`, bundled **QuickJS-ng `qjs.exe`** inside `.exe`).
- 🔄 **Live `yt-dlp` auto-updater & background `FFmpeg` bootstrap** (SHA256 verified from PyPI) so downloads recover automatically after platform JS changes.
- 🎯 **Fixed YouTube 360p quality downgrade**, restoring full 4K, 2K, 1080p, and MP3 selection.
- 🔌 **Bundled Pin Bridge (ports 8765, 8766, 8767)** for Pinterest AutoPost with RFC 5987 UTF-8 filename fix.
- 🛠️ Fixed frozen progress bar, YouTube thumbnail 404 fallback, Instagram hang, and trimmed `.exe` down to 41.8 MB.

### v1.9.9 (2026-05-13)
- 🔥 **ULTIMATE TURBO Edition**
- ⚡ 8 thread multi-threaded download + 15 retries + 10MB chunks
- 🖼️ Bulk thumbnail download
- 📊 Animated 30 day statistics bar chart
- 🔄 Automatic update check from GitHub Releases
- ☕ Hover QR popup to buy the author a coffee
- 🎨 "⚡ START DOWNLOAD NOW" button on the Bulk tab
- 📐 Optimized UI layout, fully visible on every tab
- 🛡️ Detailed error handling, shows which link failed and why
- 📋 Quick paste button (📋) for the link box
- 🏷️ Scrolling thank-you marquee

### v1.9.0 (2026-05-12)
- 🚀 **Professional Edition**
- ⚡ New UI with a professional header logo
- 📊 Global tracking system (Google Sheet API)
- 🖼️ Fixed icon and logo display on Windows
- 🔧 Improved download speed and stability

### v1.0.0 (2026-04-29)
- 🎉 First release
- ▶ Single video download from 1000+ platforms
- ⏬ Bulk download of many links at once
- 📡 Scan & download a whole YouTube/TikTok channel
- 🖼 High quality thumbnail download
- 🕓 Download history
- 📁 Custom save folder

---

⭐ **If you find it useful, please Star this repo!** ⭐


---

Made by [DUCPT](https://ducpt.com/?utm_source=github&utm_medium=readme&utm_campaign=pro-video-downloader): AI agents, automation and digital products for one-person businesses. This tool: https://ducpt.com/bai-viet/pro-video-downloader-tai-video-youtube-tiktok-facebook/?utm_source=github&utm_medium=readme&utm_campaign=pro-video-downloader
