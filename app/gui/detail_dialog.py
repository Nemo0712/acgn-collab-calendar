"""活动详情对话框：展示详情、设置提醒、备注、收藏。"""
from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)

from models import Event


REMINDER_OPTIONS = [
    ("不提醒", 0),
    ("提前 1 小时", 60),
    ("提前 3 小时", 180),
    ("提前 1 天", 1440),
    ("提前 2 天", 2880),
    ("提前 3 天", 4320),
    ("提前 7 天", 10080),
]


class DetailDialog(QDialog):
    """详情 + 编辑对话框。"""

    def __init__(self, event: Event, parent=None):
        super().__init__(parent)
        self.ev = event  # 不能用 self.event，会覆盖 QWidget.event() 方法
        self.setWindowTitle("活动详情")
        self.setMinimumWidth(480)
        self._build()

    def _build(self):
        ev = self.ev
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)

        title = QLabel(ev.title)
        title.setObjectName("detailTitle")
        title.setWordWrap(True)
        lay.addWidget(title)

        # 标签行（颜色由主题 QSS 驱动）
        tags_lay = QHBoxLayout()
        for text in (ev.region_scope, ev.category, ev.product_type):
            if text and text != "其他":
                chip = QLabel(text)
                chip.setObjectName("tagChip")
                tags_lay.addWidget(chip)
        tags_lay.addStretch()
        lay.addLayout(tags_lay)

        # 基本信息
        info = [
            ("时间", ev.date_label),
            ("地点", (ev.city + " " + ev.venue).strip() or "待定"),
            ("联名品牌", ev.brand_partner or "—"),
            ("联名 IP", ev.ip_work or "—"),
            ("价格", ev.price_range or "待定"),
            ("来源", ev.source_name or "—"),
        ]
        for label, value in info:
            row = QHBoxLayout()
            lbl = QLabel(label)
            lbl.setObjectName("detailLabel")
            lbl.setFixedWidth(90)
            val = QLabel(str(value))
            val.setObjectName("detailValue")
            val.setWordWrap(True)
            row.addWidget(lbl)
            row.addWidget(val, stretch=1)
            lay.addLayout(row)

        # 描述
        if ev.description:
            desc_label = QLabel("活动介绍")
            desc_label.setObjectName("detailLabel")
            lay.addWidget(desc_label)
            desc = QLabel(ev.description[:300])
            desc.setObjectName("detailDesc")
            desc.setWordWrap(True)
            lay.addWidget(desc)

        # 提醒设置
        remind_label = QLabel("提醒设置")
        remind_label.setObjectName("detailLabel")
        lay.addWidget(remind_label)
        self.remind_combo = QComboBox()
        for text, minutes in REMINDER_OPTIONS:
            self.remind_combo.addItem(text, minutes)
        idx = self.remind_combo.findData(ev.reminder_minutes)
        self.remind_combo.setCurrentIndex(idx if idx >= 0 else 3)
        lay.addWidget(self.remind_combo)

        # 备注
        note_label = QLabel("我的备注")
        note_label.setObjectName("detailLabel")
        lay.addWidget(note_label)
        self.note_edit = QTextEdit()
        self.note_edit.setPlainText(ev.note)
        self.note_edit.setMaximumHeight(70)
        self.note_edit.setPlaceholderText("记下想买的东西、约会时间…")
        lay.addWidget(self.note_edit)

        # 按钮行
        btn_lay = QHBoxLayout()
        self.fav_btn = QPushButton("已加入日历" if ev.favorite else "加入我的日历")
        self.fav_btn.setCheckable(True)
        self.fav_btn.setChecked(ev.favorite)
        self.fav_btn.setObjectName("primaryBtn")
        btn_lay.addWidget(self.fav_btn)

        if ev.ticket_url:
            link_btn = QPushButton("打开活动页")
            link_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(ev.ticket_url)))
            btn_lay.addWidget(link_btn)

        btn_lay.addStretch()
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        btn_lay.addWidget(close_btn)
        lay.addLayout(btn_lay)

    def get_result(self) -> dict:
        return {
            "favorite": self.fav_btn.isChecked(),
            "reminder_minutes": self.remind_combo.currentData(),
            "note": self.note_edit.toPlainText().strip(),
        }
