"""左侧导航栏：A 活动资讯 / B 活动日历 / C 自选日历（MIUI 列表风格）。"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QLabel, QPushButton, QVBoxLayout, QWidget


class NavSidebar(QWidget):
    """左侧导航，选中板块时发出 navChanged(section_key)。"""

    navChanged = Signal(str)

    SECTIONS = [
        ("A", "活动资讯", "发现联名活动"),
        ("B", "活动日历", "全部活动时间轴"),
        ("C", "自选日历", "我的收藏与提醒"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("navSidebar")
        self._buttons: dict[str, QPushButton] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 12, 0, 12)
        lay.setSpacing(2)

        for key, title, subtitle in self.SECTIONS:
            btn = QPushButton()
            btn.setObjectName("navBtn")
            btn.setCheckable(True)
            btn.setText(f"{key}   {title}\n      {subtitle}")
            btn.setToolTip(f"{title} — {subtitle}")
            btn.clicked.connect(lambda checked=False, k=key: self.navChanged.emit(k))
            self._group.addButton(btn)
            self._buttons[key] = btn
            lay.addWidget(btn)

        lay.addStretch()

        # 底部版本信息
        ver = QLabel("v1.0 · 三板块版")
        ver.setObjectName("navVersion")
        ver.setAlignment(Qt.AlignCenter)
        lay.addWidget(ver)

        # 默认选中 A
        self._buttons["A"].setChecked(True)

    def set_current(self, key: str):
        if key in self._buttons:
            self._buttons[key].setChecked(True)

    def current(self) -> str:
        for key, btn in self._buttons.items():
            if btn.isChecked():
                return key
        return "A"
