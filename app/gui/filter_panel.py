"""筛选面板：活动类型、联名产品类型、地域、IP、品牌、城市、关键词、收藏。"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from models import ACTIVITY_TYPES, PRODUCT_TYPES, REGION_SCOPES


class FilterPanel(QWidget):
    """筛选条件面板，条件变化时发出 signals。"""

    filtersChanged = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build()
        self._connect()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(8)

        # 关键词搜索
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索活动 / IP / 品牌…")
        lay.addWidget(self.search)

        # 地域类型
        self.region_combo = QComboBox()
        self.region_combo.addItem("全部地域", "")
        for r in REGION_SCOPES:
            self.region_combo.addItem(r, r)
        lay.addWidget(self._labeled("地域范围", self.region_combo))

        # 活动类型
        self.activity_combo = QComboBox()
        self.activity_combo.addItem("全部活动类型", "")
        for a in ACTIVITY_TYPES:
            self.activity_combo.addItem(a, a)
        lay.addWidget(self._labeled("活动类型", self.activity_combo))

        # 产品类型
        self.product_combo = QComboBox()
        self.product_combo.addItem("全部产品类型", "")
        for p in PRODUCT_TYPES:
            self.product_combo.addItem(p, p)
        lay.addWidget(self._labeled("联名产品类型", self.product_combo))

        # IP / 品牌
        self.ip_combo = QComboBox()
        self.ip_combo.addItem("全部 IP", "")
        lay.addWidget(self._labeled("联名 IP", self.ip_combo))

        self.brand_combo = QComboBox()
        self.brand_combo.addItem("全部品牌", "")
        lay.addWidget(self._labeled("联名品牌", self.brand_combo))

        # 城市
        self.city_combo = QComboBox()
        self.city_combo.addItem("全部城市", "")
        lay.addWidget(self._labeled("城市", self.city_combo))

        # 仅看收藏
        self.fav_only = QCheckBox("★ 仅看我的日历")
        lay.addWidget(self.fav_only)

    def _labeled(self, text: str, widget: QWidget) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        lbl = QLabel(text)
        lbl.setObjectName("filterLabel")
        lay.addWidget(lbl)
        lay.addWidget(widget)
        return w

    def _connect(self):
        self.search.textChanged.connect(lambda: self._emit())
        self.region_combo.currentIndexChanged.connect(lambda: self._emit())
        self.activity_combo.currentIndexChanged.connect(lambda: self._emit())
        self.product_combo.currentIndexChanged.connect(lambda: self._emit())
        self.ip_combo.currentIndexChanged.connect(lambda: self._emit())
        self.brand_combo.currentIndexChanged.connect(lambda: self._emit())
        self.city_combo.currentIndexChanged.connect(lambda: self._emit())
        self.fav_only.stateChanged.connect(lambda: self._emit())

    def _emit(self):
        self.filtersChanged.emit(self.get_filters())

    def get_filters(self) -> dict:
        return {
            "keyword": self.search.text().strip(),
            "region": self.region_combo.currentData() or "",
            "activity": self.activity_combo.currentData() or "",
            "product": self.product_combo.currentData() or "",
            "ip": self.ip_combo.currentData() or "",
            "brand": self.brand_combo.currentData() or "",
            "city": self.city_combo.currentData() or "",
            "fav_only": self.fav_only.isChecked(),
        }

    def update_options(self, ips: list[str], brands: list[str], cities: list[str]):
        """动态更新 IP / 品牌 / 城市下拉选项（保留当前选择）。"""
        for combo, items in (
            (self.ip_combo, ips),
            (self.brand_combo, brands),
            (self.city_combo, cities),
        ):
            current = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("全部" + (" IP" if combo is self.ip_combo else "品牌" if combo is self.brand_combo else "城市"), "")
            for it in items:
                combo.addItem(it, it)
            idx = combo.findData(current)
            combo.setCurrentIndex(idx if idx >= 0 else 0)
            combo.blockSignals(False)

    def reset(self):
        self.blockSignals(True)
        self.search.clear()
        self.region_combo.setCurrentIndex(0)
        self.activity_combo.setCurrentIndex(0)
        self.product_combo.setCurrentIndex(0)
        self.ip_combo.setCurrentIndex(0)
        self.brand_combo.setCurrentIndex(0)
        self.city_combo.setCurrentIndex(0)
        self.fav_only.setChecked(False)
        self.blockSignals(False)
        self._emit()
