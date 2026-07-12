# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec — YouTube Downloader (macOS Apple Silicon / arm64)
# Build: pyinstaller YTDownloader.spec --clean --noconfirm

from PyInstaller.utils.hooks import collect_all, collect_data_files

# yt-dlp tiene ~600 extractores que se importan dinámicamente
yt_dlp_datas, yt_dlp_binaries, yt_dlp_hiddenimports = collect_all("yt_dlp")

# certifi provee los certificados SSL
certifi_datas = collect_data_files("certifi")

a = Analysis(
    ["yt_downloader_mac.py"],
    pathex=[],
    binaries=[
        # ffmpeg ARM64 desde Homebrew, empaquetado dentro del .app
        ("/opt/homebrew/bin/ffmpeg", "bin"),
    ] + yt_dlp_binaries,
    datas=yt_dlp_datas + certifi_datas + [
        ("icon.icns", "."),
    ],
    hiddenimports=yt_dlp_hiddenimports + [
        "PyQt5.sip",
        "PyQt5.QtCore",
        "PyQt5.QtGui",
        "PyQt5.QtWidgets",
        "certifi",
        "mutagen",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "pandas"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="YouTube Downloader",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch="arm64",
    codesign_identity=None,
    entitlements_file=None,
    icon="icon.icns",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="YouTube Downloader",
)

app = BUNDLE(
    coll,
    name="YouTube Downloader.app",
    icon="icon.icns",
    bundle_identifier="com.ytdownloader.desktop",
    info_plist={
        "CFBundleDisplayName":    "YouTube Downloader",
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleVersion":        "1",
        "NSPrincipalClass":       "NSApplication",
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": "12.0",
        "NSAppleScriptEnabled":   False,
        "LSUIElement":            False,
        # Permisos de red
        "NSAppTransportSecurity": {
            "NSAllowsArbitraryLoads": True,
        },
    },
)
