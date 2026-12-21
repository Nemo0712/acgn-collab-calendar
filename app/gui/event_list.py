"""活动列表组件：MIUI 列表项风格卡片，颜色全部由主题 QSS 驱动。"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from models import Event

try:
    from .theme import region_code
except ImportError:  # 直接运行脚本时
    from theme import region_code


class EventCard(QWidget):
    """单个活动卡片。"""

    toggleFavorite = Signal(str)
    detailRequested = Signal(str)

    def __init__(self, event: Event, parent=None):
        super().__init__(parent)
        self.ev = event  # 不能用 self.event，会覆盖 QWidget.event() 方法
        self._build()

    def _build(self):
        ev = self.ev
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 6, 8, 6)
        root.setSpacing(3)

        # 第一行：标题 + 收藏
        top = QHBoxLayout()
        title = QLabel(ev.title)
        title.setObjectName("cardTitle")
        title.setWordWrap(True)
        top.addWidget(title, stretch=1)

        fav_btn = QPushButton("★" if ev.favorite else "☆")
        fav_btn.setObjectName("favBtnOn" if ev.favorite else "favBtnOff")
        fav_btn.setToolTip("加入/移出我的日历")
        fav_btn.clicked.connect(lambda: self.toggleFavorite.emit(ev.id))
        top.addWidget(fav_btn)
        root.addLayout(top)

        # 第二行：日期 + 城市（MIUI 风格：去掉 emoji，用中点分隔）
        meta = QLabel()
        city_txt = f" · {ev.city}" if ev.city else ""
        meta.setText(f"{ev.date_label}{city_txt}")
        meta.setObjectName("cardMeta")
        root.addWidget(meta)

        # 第三行：标签（颜色由 QSS 属性选择器控制）
        tags = QHBoxLayout()
        tags.setSpacing(4)

        region_chip = QLabel(ev.region_scope)
        region_chip.setObjectName("regionChip")
        region_chip.setProperty("region", region_code(ev.region_scope))
        tags.addWidget(region_chip)

        for text in (
            ev.brand_partner[:12] if ev.brand_partner else "",
            ev.ip_work[:12] if ev.ip_work else "",
            ev.product_type if ev.product_type and ev.product_type != "其他" else "",
        ):
            if text:
                chip = QLabel(text)
                chip.setObjectName("metaChip")
                tags.addWidget(chip)
        tags.addStretch()
        root.addLayout(tags)

        self.setCursor(Qt.PointingHandCursor)

    def mouseDoubleClickEvent(self, event):
        self.detailRequested.emit(self.ev.id)
        super().mouseDoubleClickEvent(event)


class EventListWidget(QListWidget):
    """活动列表容器。"""

    detailRequested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSelectionMode(QListWidget.SingleSelection)
        self.itemClicked.connect(self._on_item_clicked)

    def set_events(self, events: list[Event], on_favorite_changed=None, on_detail=None):
        self.clear()
        self._on_favorite_changed = on_favorite_changed
        self._on_detail = on_detail
        for ev in events:
            item = QListWidgetItem(self)
            card = EventCard(ev)
            card.setMinimumHeight(80)
            item.setSizeHint(card.sizeHint())
            if on_favorite_changed:
                card.toggleFavorite.connect(on_favorite_changed)
            if on_detail:
                card.detailRequested.connect(on_detail)
            self.setItemWidget(item, card)
            item.setData(Qt.UserRole, ev.id)

    def _on_item_clicked(self, item):
        eid = item.data(Qt.UserRole)
        if eid:
            self.detailRequested.emit(eid)
