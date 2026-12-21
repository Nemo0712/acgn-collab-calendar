"""MIUI9 风格主题系统：扁平、克制、双模式 + 可切换主题色。

设计取向（相对旧版"AI 味"的区别）：
- 去掉粉紫渐变、大圆角、毛玻璃、emoji 堆砌
- 纯色标题栏 + 1px 分割线、4px 小圆角、紧凑字号
- 浅色/深色两套"中性基底" + 一个可切换的主题色（accent）
- 所有强调色由主题色按 HSV 算法实时派生，切换主题色时全界面统一变化

由 ThemeManager 统一管理并持久化；QSS 由 string.Template 生成；
业务组件通过 objectName / Qt 属性选择器取色，主题切换只需替换 QSS。
"""
from __future__ import annotations

import colorsys
from string import Template

from PySide6.QtCore import QObject, QSettings, Signal

LIGHT = "light"
DARK = "dark"
DEFAULT_ACCENT = "#FF6900"

# 预设主题色（名称, 色值）—— 参考 Windows 设置「个性化 > 颜色」的色块网格
ACCENT_PRESETS: list[tuple[str, str]] = [
    ("MIUI 橙", "#FF6900"),
    ("极客蓝", "#2962FF"),
    ("樱花粉", "#EC407A"),
    ("薄荷绿", "#00BFA5"),
    ("紫罗兰", "#7C4DFF"),
    ("中国红", "#E53935"),
    ("青柠绿", "#7CB342"),
    ("石墨灰", "#607D8B"),
]

# 中性基底：与主题色无关的部分（背景、文字、边框、地域语义色等）
_NEUTRAL_LIGHT: dict[str, str] = {
    "bg": "#F4F4F4",
    "surface": "#FFFFFF",
    "surface_alt": "#FAFAFA",
    "header": "#FFFFFF",
    "header_text": "#212121",
    "text": "#333333",
    "text_secondary": "#757575",
    "text_tertiary": "#9E9E9E",
    "divider": "#E8E8E8",
    "border": "#E0E0E0",
    "input_bg": "#FFFFFF",
    "input_border": "#DCDCDC",
    "star_off": "#C7C7C7",
    "dot_online": "#2962FF",
    "dot_overseas": "#43A047",
    "dot_other": "#9E9E9E",
    "chip_online_bg": "#E8F0FF", "chip_online_fg": "#2962FF",
    "chip_overseas_bg": "#E8F5E9", "chip_overseas_fg": "#2E7D32",
    "chip_other_bg": "#EFEFEF", "chip_other_fg": "#757575",
    "chip_meta_bg": "#F5F5F5", "chip_meta_fg": "#757575",
    "scroll_handle": "#C7C7C7",
    "scroll_hover": "#9E9E9E",
    "other_month_text": "#C7C7C7",
}

_NEUTRAL_DARK: dict[str, str] = {
    "bg": "#1E1E1E",
    "surface": "#2A2A2A",
    "surface_alt": "#242424",
    "header": "#2A2A2A",
    "header_text": "#F5F5F5",
    "text": "#E8E8E8",
    "text_secondary": "#AAAAAA",
    "text_tertiary": "#808080",
    "divider": "#3A3A3A",
    "border": "#3A3A3A",
    "input_bg": "#333333",
    "input_border": "#4A4A4A",
    "star_off": "#666666",
    "dot_online": "#64B5F6",
    "dot_overseas": "#81C784",
    "dot_other": "#757575",
    "chip_online_bg": "#1E3A5F", "chip_online_fg": "#82B1FF",
    "chip_overseas_bg": "#1B3D2E", "chip_overseas_fg": "#81C784",
    "chip_other_bg": "#3A3A3A", "chip_other_fg": "#BDBDBD",
    "chip_meta_bg": "#383838", "chip_meta_fg": "#AAAAAA",
    "scroll_handle": "#555555",
    "scroll_hover": "#777777",
    "other_month_text": "#666666",
}

_NEUTRALS = {LIGHT: _NEUTRAL_LIGHT, DARK: _NEUTRAL_DARK}


# ---------- 颜色工具 ----------

def normalize_hex(value: str) -> str | None:
    """校验并规范化 #RRGGBB，非法返回 None。"""
    if not isinstance(value, str):
        return None
    s = value.strip().lstrip("#")
    if len(s) != 6:
        return None
    try:
        int(s, 16)
    except ValueError:
        return None
    return "#" + s.upper()


def _hex_to_hsv(hex_color: str) -> tuple[float, float, float]:
    s = hex_color.lstrip("#")
    r, g, b = (int(s[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return colorsys.rgb_to_hsv(r, g, b)


def _hsv_to_hex(h: float, s: float, v: float) -> str:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, min(1.0, max(0.0, s)), min(1.0, max(0.0, v)))
    return "#{:02X}{:02X}{:02X}".format(round(r * 255), round(g * 255), round(b * 255))


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return min(hi, max(lo, x))


def derive_accent_colors(base_hex: str, mode: str) -> dict[str, str]:
    """从单一主题色派生全部强调色，保证浅色/深色下都协调可读。"""
    base = normalize_hex(base_hex) or DEFAULT_ACCENT
    h, s, v = _hex_to_hsv(base)
    r, g, b = (int(base.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255  # 用于决定按钮文字色

    if mode == DARK:
        # 深色底：提亮主色以保证可见度，派生出暗色调的柔和背景
        accent = _hsv_to_hex(h, s * 0.82, max(0.72, min(1.0, v * 1.06)))
        hover = _hsv_to_hex(h, s * 0.72, min(1.0, v * 1.18 + 0.08))
        soft = _hsv_to_hex(h, s * 0.38, _clamp(v * 0.22, 0.14, 0.26))
        border = _hsv_to_hex(h, s * 0.42, _clamp(v * 0.34, 0.22, 0.38))
        on_accent = "#1A1A1A"
        star_on = hover
    else:
        # 浅色底：主色保持原样，派生出很淡的柔和背景与淡边框
        accent = base
        hover = _hsv_to_hex(h, s, v * 0.86)
        soft = _hsv_to_hex(h, s * 0.12, 0.975)
        border = _hsv_to_hex(h, s * 0.32, 0.94)
        on_accent = "#FFFFFF" if luminance < 0.62 else "#1A1A1A"
        star_on = _hsv_to_hex(h, s * 0.95, min(1.0, v * 1.04))

    return {
        "accent": accent,
        "accent_hover": hover,
        "accent_soft": soft,
        "accent_border": border,
        "on_accent": on_accent,
        "selected_bg": soft,
        "selected_border": accent,
        "star_on": star_on,
        "dot_offline": accent,
        "chip_offline_bg": _hsv_to_hex(h, s * 0.11, 0.97 if mode == LIGHT else _clamp(v * 0.2, 0.14, 0.26)),
        "chip_offline_fg": hover,
        "today_bg": soft,
        "today_border": accent,
        "today_text": hover,
    }


def build_palette(mode: str, accent_hex: str) -> dict[str, str]:
    palette = dict(_NEUTRALS.get(mode, _NEUTRAL_LIGHT))
    palette.update(derive_accent_colors(accent_hex, mode))
    return palette


def region_code(region: str) -> str:
    """把中文地域范围映射为 QSS 属性选择器使用的英文代码。"""
    return {
        "国内线下": "offline",
        "国内线上": "online",
        "国外线上": "overseas",
    }.get(region, "other")

_QSS_TEMPLATE = Template(r"""
/* ============ 全局（MIUI9：扁平、紧凑、无渐变） ============ */
QWidget {
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", sans-serif;
    font-size: 12px;
    color: ${text};
    background-color: ${bg};
}
QMainWindow, QDialog { background-color: ${bg}; }

/* ============ 顶部标题栏：纯色 + 底部分割线 ============ */
#headerBar {
    background-color: ${header};
    border-bottom: 1px solid ${divider};
}
#appTitle { font-size: 15px; font-weight: bold; color: ${header_text}; }
#appSubtitle { font-size: 10px; color: ${text_tertiary}; }
#headerBtn {
    background-color: transparent;
    color: ${text_secondary};
    border: 1px solid ${border};
    border-radius: 4px;
    padding: 5px 12px;
}
#headerBtn:hover { background-color: ${accent_soft}; color: ${accent}; border-color: ${accent}; }
#headerBtn:pressed { background-color: ${divider}; }
#themeBtn {
    background-color: ${accent_soft};
    color: ${accent};
    border: 1px solid ${accent_border};
    border-radius: 4px;
    padding: 5px 12px;
    font-weight: bold;
}
#themeBtn:hover { background-color: ${accent}; color: ${on_accent}; border-color: ${accent}; }
#accentBtn {
    background-color: ${surface};
    color: ${text};
    border: 1px solid ${border};
    border-radius: 4px;
    padding: 5px 12px 5px 8px;
}
#accentBtn:hover { border-color: ${accent}; color: ${accent}; }

/* ============ 颜色选择器弹窗 ============ */
#presetSwatch { border: 2px solid transparent; border-radius: 4px; }
#presetSwatch:hover { border: 2px solid ${accent}; }
#colorPreview { border: 1px solid ${border}; border-radius: 4px; }

/* ============ 分组与标签 ============ */
QGroupBox {
    background-color: ${surface};
    border: 1px solid ${border};
    border-radius: 4px;
    margin-top: 12px;
    padding: 14px 10px 10px 10px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 6px;
    color: ${accent};
    font-size: 12px;
    font-weight: bold;
}
QLabel { background: transparent; }
#sectionHeader { font-size: 14px; font-weight: bold; color: ${text}; }
#sectionDesc, #sectionTitle { font-size: 11px; color: ${text_secondary}; }
#hintLabel { font-size: 10px; color: ${text_tertiary}; }
#statValue { font-size: 20px; font-weight: bold; color: ${accent}; }
#statLabel { font-size: 10px; color: ${text_secondary}; }
#filterLabel { font-size: 10px; color: ${text_secondary}; }

/* ============ 输入控件 ============ */
QComboBox, QLineEdit, QSpinBox, QTextEdit {
    background-color: ${input_bg};
    border: 1px solid ${input_border};
    border-radius: 4px;
    padding: 5px 8px;
    color: ${text};
    selection-background-color: ${accent};
}
QComboBox:hover, QLineEdit:hover, QSpinBox:hover, QTextEdit:hover { border: 1px solid ${accent}; }
QComboBox:focus, QLineEdit:focus, QTextEdit:focus { border: 1px solid ${accent}; }
QComboBox::drop-down { border: none; width: 18px; }
QComboBox QAbstractItemView {
    border: 1px solid ${border};
    border-radius: 4px;
    background-color: ${surface};
    color: ${text};
    selection-background-color: ${accent_soft};
    selection-color: ${accent};
}

/* ============ 按钮：MIUI 扁平 ============ */
QPushButton {
    background-color: ${surface};
    border: 1px solid ${border};
    border-radius: 4px;
    padding: 6px 12px;
    color: ${text};
}
QPushButton:hover { background-color: ${accent_soft}; border-color: ${accent_border}; color: ${accent}; }
QPushButton:pressed { background-color: ${divider}; }
QPushButton:checked { background-color: ${accent}; color: ${on_accent}; border-color: ${accent}; }
QPushButton:disabled { color: ${text_tertiary}; background-color: ${surface_alt}; border-color: ${divider}; }

#primaryBtn {
    background-color: ${accent};
    color: ${on_accent};
    border: 1px solid ${accent};
    border-radius: 4px;
    padding: 6px 14px;
    font-weight: bold;
}
#primaryBtn:hover { background-color: ${accent_hover}; border-color: ${accent_hover}; }
#primaryBtn:pressed { background-color: ${accent_hover}; }
#primaryBtn:disabled { background-color: ${divider}; border-color: ${divider}; color: ${text_tertiary}; }

#favBtnOn, #favBtnOff {
    font-size: 16px;
    padding: 0 4px;
    border: none;
    background: transparent;
}
#favBtnOn { color: ${star_on}; }
#favBtnOff { color: ${star_off}; }
#favBtnOn:hover, #favBtnOff:hover { background: transparent; border: none; }

/* ============ 日历 ============ */
#calendarNavBtn {
    background-color: ${surface};
    border: 1px solid ${border};
    border-radius: 4px;
    font-size: 14px;
    min-width: 28px;
    min-height: 24px;
}
#calendarMonthLabel { font-size: 14px; font-weight: bold; color: ${text}; }
#weekdayLabel { font-size: 10px; color: ${text_secondary}; font-weight: bold; padding: 2px; }
#dayCell { border: 1px solid ${divider}; border-radius: 4px; background-color: ${surface}; }
#dayCell:hover { border: 1px solid ${accent}; background-color: ${accent_soft}; }
#dayCellSelected { border: 2px solid ${accent}; border-radius: 4px; background-color: ${selected_bg}; }
#dayCellToday { border: 1px solid ${accent}; border-radius: 4px; background-color: ${today_bg}; }
#dayNumber { font-size: 12px; color: ${text}; }
#dayNumberToday { font-size: 12px; font-weight: bold; color: ${today_text}; }
#dayOtherMonth { color: ${other_month_text}; }
#eventDot { border-radius: 2px; }
#eventDot[region="offline"] { color: ${dot_offline}; }
#eventDot[region="online"] { color: ${dot_online}; }
#eventDot[region="overseas"] { color: ${dot_overseas}; }
#eventDot[region="other"] { color: ${dot_other}; }
#eventCountBadge {
    font-size: 9px;
    color: ${on_accent};
    background-color: ${accent};
    border-radius: 2px;
    padding: 0 3px;
}

/* ============ 列表与活动卡片（MIUI 列表项风格） ============ */
QListWidget, QListView {
    background-color: ${surface};
    border: 1px solid ${border};
    border-radius: 4px;
    padding: 2px;
}
QListWidget::item {
    background-color: ${surface};
    border: none;
    border-bottom: 1px solid ${divider};
    padding: 6px;
    margin: 0;
}
QListWidget::item:hover { background-color: ${surface_alt}; }
QListWidget::item:selected { background-color: ${selected_bg}; }
#cardTitle { font-size: 12px; font-weight: bold; color: ${text}; }
#cardMeta { font-size: 10px; color: ${text_secondary}; }
#regionChip { border-radius: 2px; padding: 1px 6px; font-size: 10px; }
#regionChip[region="offline"] { background-color: ${chip_offline_bg}; color: ${chip_offline_fg}; }
#regionChip[region="online"] { background-color: ${chip_online_bg}; color: ${chip_online_fg}; }
#regionChip[region="overseas"] { background-color: ${chip_overseas_bg}; color: ${chip_overseas_fg}; }
#regionChip[region="other"] { background-color: ${chip_other_bg}; color: ${chip_other_fg}; }
#metaChip {
    background-color: ${chip_meta_bg};
    color: ${chip_meta_fg};
    border-radius: 2px;
    padding: 1px 6px;
    font-size: 10px;
}

/* ============ 滚动条（MIUI 细条） ============ */
QScrollBar:vertical { border: none; background: transparent; width: 6px; margin: 0; }
QScrollBar::handle:vertical { background-color: ${scroll_handle}; border-radius: 3px; min-height: 20px; }
QScrollBar::handle:vertical:hover { background-color: ${scroll_hover}; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { border: none; height: 0; }
QScrollBar:horizontal { border: none; background: transparent; height: 6px; }
QScrollBar::handle:horizontal { background-color: ${scroll_handle}; border-radius: 3px; min-width: 20px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { border: none; width: 0; }

/* ============ 详情弹窗 ============ */
#detailTitle { font-size: 14px; font-weight: bold; color: ${text}; }
#detailLabel { font-size: 11px; color: ${text_secondary}; }
#detailValue { font-size: 12px; color: ${text}; }
#detailDesc { color: ${text_secondary}; font-size: 11px; }
#tagChip {
    font-size: 10px;
    color: ${accent};
    background-color: ${accent_soft};
    border: 1px solid ${accent_border};
    border-radius: 2px;
    padding: 2px 8px;
}
#linkLabel { color: ${accent}; text-decoration: underline; }

/* ============ 状态栏 / 面板框 ============ */
QStatusBar { background-color: ${surface}; border-top: 1px solid ${divider}; color: ${text_secondary}; }
QStatusBar QLabel { padding: 2px 8px; font-size: 11px; }
#statsBox, #reminderBox {
    background-color: ${surface};
    border: 1px solid ${border};
    border-radius: 4px;
}
#reminderBrowser { border: none; background: transparent; color: ${text}; font-size: 11px; }
#emptyState { font-size: 12px; color: ${text_tertiary}; padding: 30px; }
#remindItem { background: ${surface_alt}; border-radius: 2px; }

/* ============ 左侧导航（MIUI 设置列表风格） ============ */
#navSidebar { background-color: ${surface}; border-right: 1px solid ${divider}; }
#navBtn {
    text-align: left;
    padding: 10px 14px;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 0;
    background-color: transparent;
    color: ${text};
    font-size: 12px;
    line-height: 140%;
}
#navBtn:hover { background-color: ${surface_alt}; border: none; border-left: 3px solid transparent; }
#navBtn:checked {
    background-color: ${selected_bg};
    border: none;
    border-left: 3px solid ${accent};
    color: ${accent};
    font-weight: bold;
}
#navVersion { font-size: 9px; color: ${text_tertiary}; padding: 8px; }
""")


def build_qss(mode: str, accent_hex: str = DEFAULT_ACCENT) -> str:
    """按主题模式 + 主题色生成 QSS。"""
    return _QSS_TEMPLATE.substitute(build_palette(mode, accent_hex))


class ThemeManager(QObject):
    """统一主题管理：模式切换、主题色切换、QSS 供给、颜色查询、持久化。"""

    themeChanged = Signal()  # 模式或主题色变化时发出，界面据此整体刷新

    _SETTINGS_KEY_MODE = "mode"
    _SETTINGS_KEY_ACCENT = "accent"

    def __init__(self, parent=None):
        super().__init__(parent)
        settings = QSettings("ACGNCalendar", "Theme")
        mode = settings.value(self._SETTINGS_KEY_MODE, LIGHT)
        self._mode = mode if mode in (LIGHT, DARK) else LIGHT
        saved_accent = normalize_hex(settings.value(self._SETTINGS_KEY_ACCENT, DEFAULT_ACCENT))
        self._accent = saved_accent or DEFAULT_ACCENT

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def is_dark(self) -> bool:
        return self._mode == DARK

    @property
    def accent_hex(self) -> str:
        return self._accent

    def palette(self) -> dict[str, str]:
        return build_palette(self._mode, self._accent)

    def color(self, key: str, default: str = "") -> str:
        return self.palette().get(key, default)

    def qss(self) -> str:
        return build_qss(self._mode, self._accent)

    def set_mode(self, mode: str):
        if mode not in (LIGHT, DARK) or mode == self._mode:
            return
        self._mode = mode
        self._save()
        self.themeChanged.emit()

    def set_accent(self, hex_color: str):
        """设置主题色（支持 #RRGGBB，非法值忽略）。"""
        normalized = normalize_hex(hex_color)
        if not normalized or normalized == self._accent:
            return
        self._accent = normalized
        self._save()
        self.themeChanged.emit()

    def toggle(self):
        self.set_mode(DARK if self._mode == LIGHT else LIGHT)

    def button_text(self) -> str:
        """主题切换按钮文案：显示将要切换到的模式。"""
        return "浅色" if self.is_dark else "深色"

    def _save(self):
        settings = QSettings("ACGNCalendar", "Theme")
        settings.setValue(self._SETTINGS_KEY_MODE, self._mode)
        settings.setValue(self._SETTINGS_KEY_ACCENT, self._accent)
        settings.sync()


# 兼容旧导入：默认浅色 QSS（主题管理器优先）
QSS = build_qss(LIGHT)
