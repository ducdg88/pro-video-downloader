# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_all

_cc_datas, _cc_bins, _cc_hidden = collect_all('curl_cffi')
_ejs_datas, _ejs_bins, _ejs_hidden = collect_all('yt_dlp_ejs')

_excludes = [
    'jedi', 'IPython', 'ipykernel', 'ipywidgets', 'jupyter', 'notebook',
    'matplotlib', 'numpy', 'scipy', 'pandas', 'sklearn', 'torch', 'torchvision',
    'torchaudio', 'cv2', 'playwright', 'selenium', 'PyQt5', 'PyQt6', 'PySide6',
    'wx', 'pytest', 'sphinx', 'docutils', 'black', 'mypy', 'pylint', 'flake8',
    'yt_dlp_plugins', 'tkinter.test', 'test', 'unittest.mock',
]

a = Analysis(
    ['app.py'],
    pathex=['.'],
    binaries=_cc_bins + _ejs_bins + [('bin/qjs.exe', 'bin')],
    datas=[
        ('donors.json', '.'),
        ('coffee.png', '.'),
        ('real_qr.png', '.'),
        ('icon.ico', '.'),
    ] + _cc_datas + _ejs_datas,
    hiddenimports=_cc_hidden + _ejs_hidden + ['downloader_core', 'pin_bridge', 'yt_dlp'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=_excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Pro_VideoDownloader_HoangDuc',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['icon.ico'],
)
