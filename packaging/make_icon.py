"""生成应用图标（MIUI9 扁平风格）。

用 QPainter 绘制矢量感图形，导出多尺寸 PNG，再组装成 PNG 压缩的 ICO。
小尺寸自动简化细节，保证 16x16 / 32x32 下依然可辨识。

运行：QT_QPA_PLATFORM=offscreen python packaging/make_icon.py
"""
from __future__ import annotations

import math
import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPainterPath, QPolygonF

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "app.ico"
SETUP_ICON = ROOT / "assets" / "setup_icon.ico"  # 传统 BMP 格式，供 Inno Setup 使用
PREVIEW = ROOT / "assets" / "app_preview.png"
SIZES = [16, 24, 32, 48, 64, 128, 256]

ACCENT = "#FF6900"       # MIUI 橙主色
HEADER = "#FF8F42"       # 日历页眉（略浅）
PAGE = "#FFFFFF"         # 日历页
CELL = "#FFE2C7"         # 日期格
STAR = "#FFFFFF"         # 收藏星标


def _rounded(rect, radius: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(QRectF(*rect), radius, radius)
    return path


def _star(painter: QPainter, cx: float, cy: float, r: float, color: str) -> None:
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.46
        pts.append(QPointF(cx + rr * math.cos(a), cy + rr * math.sin(a)))
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(color))
    painter.drawPolygon(QPolygonF(pts))


def render(size: int) -> bytes:
    """渲染指定尺寸，返回 PNG 字节。"""
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(size / 256, size / 256)  # 始终用 256 坐标系绘制
    p.setPen(Qt.NoPen)

    simple = size <= 32

    # 1. 橙色圆角方底
    p.setBrush(QColor(ACCENT))
    p.drawPath(_rounded((8, 8, 240, 240), 54))

    # 2. 装订环（先画，稍后被日历页盖住下半部分）
    p.setBrush(QColor(PAGE))
    p.drawPath(_rounded((80, 40, 16, 48), 8))
    p.drawPath(_rounded((160, 40, 16, 48), 8))

    # 3. 白色日历页
    p.setBrush(QColor(PAGE))
    p.drawPath(_rounded((46, 64, 164, 154), 18))

    # 4. 页眉：上圆角下方角
    p.setBrush(QColor(HEADER))
    p.drawPath(_rounded((46, 64, 164, 34), 18))
    p.fillRect(QRectF(46, 82, 164, 16), QColor(HEADER))

    if simple:
        # 小尺寸：单个醒目星标
        p.setBrush(QColor(ACCENT))
        p.drawEllipse(QRectF(108, 112, 62, 62))
        _star(p, 139, 143, 25, STAR)
    else:
        # 5. 日期格 3x2（右下角留给星标）
        p.setBrush(QColor(CELL))
        for row in range(2):
            for col in range(3):
                if row == 1 and col == 2:
                    continue
                p.drawPath(_rounded((66 + col * 44, 116 + row * 42, 32, 28), 6))
        # 6. 收藏星标
        p.setBrush(QColor(ACCENT))
        p.drawEllipse(QRectF(154, 158, 32, 32))
        _star(p, 170, 174, 13, STAR)

    p.end()

    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(ba.data())


def _dib(png: bytes, size: int) -> bytes:
    """把 PNG 图标转成 ICO 所需的 32 位 DIB（BGRA + AND 掩码，自下而上）。"""
    img = QImage()
    img.loadFromData(png)
    mask_row = ((size + 31) // 32) * 4
    header = struct.pack(
        "<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0,
        size * size * 4 + mask_row * size, 0, 0, 0, 0,
    )
    xor = bytearray()
    for y in range(size - 1, -1, -1):
        for x in range(size):
            c = img.pixelColor(x, y)
            xor += bytes((c.blue(), c.green(), c.red(), c.alpha()))
    return header + bytes(xor) + b"\x00" * (mask_row * size)


def build_ico() -> bytes:
    pngs = [render(s) for s in SIZES]
    header = struct.pack("<HHH", 0, 1, len(SIZES))
    offset = 6 + 16 * len(SIZES)
    entries, body = b"", b""
    for size, data in zip(SIZES, pngs):
        dim = 0 if size == 256 else size  # ICO 中 0 表示 256
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        body += data
        offset += len(data)
    return header + entries + body


def build_setup_ico() -> bytes:
    """Inno Setup 的 SetupIconFile 需要传统 BMP/DIB 格式，不支持 PNG 压缩图标。"""
    sizes = [16, 32, 48, 256]
    dibs = [_dib(render(s), s) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries, body = b"", b""
    for size, data in zip(sizes, dibs):
        dim = 0 if size == 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        body += data
        offset += len(data)
    return header + entries + body


def main() -> None:
    app = QGuiApplication([])  # noqa: F841
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(build_ico())
    SETUP_ICON.write_bytes(build_setup_ico())
    PREVIEW.write_bytes(render(256))
    print(f"已生成 {OUT.name}: {OUT.stat().st_size} 字节，尺寸 {', '.join(map(str, SIZES))}")
    print(f"安装包图标: {SETUP_ICON.name} ({SETUP_ICON.stat().st_size} 字节, BMP/DIB)")
    print(f"预览图: {PREVIEW}")


if __name__ == "__main__":
    main()
