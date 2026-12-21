# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：onedir 模式，便于安装包携带与卸载。"""
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve().parent
APP = ROOT / "app"

datas = []
binaries = []
hiddenimports = [
    "winotify",
    "httpx",
    "parsel",
    "bs4",
    "pydantic",
    "dateutil",
    "rapidfuzz",
    "scrapers.bilibili",
    "scrapers.seed",
    "winrt.runtime",
    "winrt.windows.applicationmodel.appointments",
    "winrt.windows.foundation",
    "winrt.windows.foundation.collections",
]

for pkg in (
    "winrt.windows.applicationmodel.appointments",
    "winrt.windows.foundation",
    "winrt.windows.foundation.collections",
    "winrt.runtime",
):
    try:
        d, b, h = collect_all(pkg)
        datas.extend(d)
        binaries.extend(b)
        hiddenimports.extend(h)
    except Exception as exc:
        print(f"[spec] collect_all({pkg}) 失败: {exc}")

datas.append((str(ROOT / "THIRD_PARTY_NOTICES.md"), "."))
datas.append((str(ROOT / "README.md"), "."))

a = Analysis(
    [str(APP / "main.py")],
    pathex=[str(APP), str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["_upstream", "tkinter", "matplotlib", "numpy", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="二次元联名日历",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    icon=str(ROOT / "assets" / "app.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="二次元联名日历",
)
