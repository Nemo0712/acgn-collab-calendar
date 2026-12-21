"""月历视图组件：自定义绘制日历格子，显示活动标记，支持选日期。"""
from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from models import Event

try:
    from .theme import region_code
except ImportError:  # 直接运行脚本时
    from theme import region_code

WEEKDAYS = ["一", "二", "三", "四", "五", "六", "日"]


class DayCell(QWidget):
    """单日格子。"""

    clicked = Signal(date)

    def __init__(self, day: date, events: list[Event], is_current_month: bool, parent=None):
        super().__init__(parent)
        self.day = day
        self.events = events
        self.is_current_month = is_current_month
        self.is_today = day == datetime.now().date()
        self._build()

    def _build(self):
        self.setObjectName("dayCellSelected" if getattr(self, "_selected", False) else "dayCell")
        if self.is_today:
            self.setObjectName("dayCellToday")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(5, 4, 5, 4)
        lay.setSpacing(2)

        num = QLabel(str(self.day.day))
        num.setObjectName("dayNumberToday" if self.is_today else "dayNumber")
        if not self.is_current_month:
            num.setObjectName("dayOtherMonth")
        lay.addWidget(num)

        if self.events:
            # 最多显示 3 个圆点
            dots_widget = QWidget()
            dots = QHBoxLayout(dots_widget)
            dots.setContentsMargins(0, 0, 0, 0)
            dots.setSpacing(3)
            for ev in self.events[:3]:
                dot = QLabel("●")
                dot.setObjectName("eventDot")
                dot.setProperty("region", region_code(ev.region_scope))
                dots.addWidget(dot)
            dots.addStretch()
            lay.addWidget(dots_widget)

            if len(self.events) > 3:
                badge = QLabel(f"+{len(self.events) - 3}")
                badge.setObjectName("eventCountBadge")
                badge.setAlignment(Qt.AlignLeft)
                lay.addWidget(badge)

        lay.addStretch()
        self.setMinimumHeight(58)
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, event):
        self.clicked.emit(self.day)
        super().mousePressEvent(event)

    def set_selected(self, selected: bool):
        self._selected = selected


class CalendarWidget(QWidget):
    """月历组件。"""

    dateSelected = Signal(date)
    monthChanged = Signal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.today = datetime.now().date()
        self.year = self.today.year
        self.month = self.today.month
        self.selected_date = self.today
        self.events: list[Event] = []
        self._grid: QGridLayout | None = None
        self._build_ui()
        self.render()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(8)

        # 导航条
        nav = QHBoxLayout()
        self.prev_btn = QPushButton("‹")
        self.prev_btn.setObjectName("calendarNavBtn")
        self.prev_btn.clicked.connect(self.prev_month)
        self.next_btn = QPushButton("›")
        self.next_btn.setObjectName("calendarNavBtn")
        self.next_btn.clicked.connect(self.next_month)
        self.today_btn = QPushButton("今天")
        self.today_btn.setObjectName("calendarNavBtn")
        self.today_btn.clicked.connect(self.goto_today)

        self.month_label = QLabel()
        self.month_label.setObjectName("calendarMonthLabel")
        self.month_label.setAlignment(Qt.AlignCenter)

        nav.addWidget(self.prev_btn)
        nav.addWidget(self.next_btn)
        nav.addWidget(self.today_btn)
        nav.addStretch()
        nav.addWidget(self.month_label)
        nav.addStretch()
        lay.addLayout(nav)

        # 星期标题
        week_lay = QHBoxLayout()
        for w in WEEKDAYS:
            lbl = QLabel(w)
            lbl.setObjectName("weekdayLabel")
            lbl.setAlignment(Qt.AlignCenter)
            week_lay.addWidget(lbl)
        lay.addLayout(week_lay)

        # 日期网格容器
        self.grid_container = QWidget()
        self._grid = QGridLayout(self.grid_container)
        self._grid.setSpacing(4)
        self._grid.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.grid_container)

    def set_events(self, events: list[Event]):
        self.events = events
        self.render()

    def render(self):
        # 清空网格
        while self._grid.count():
            item = self._grid.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        self.month_label.setText(f"{self.year} 年 {self.month} 月")

        # 按日期索引事件（含多日活动展开）
        events_by_day: dict[str, list[Event]] = {}
        for ev in self.events:
            if not ev.start_date:
                continue
            dates = self._expand_event_dates(ev)
            for d in dates:
                events_by_day.setdefault(d.isoformat(), []).append(ev)

        first_weekday = date(self.year, self.month, 1).weekday()  # 0=周一
        days_in_month = monthrange(self.year, self.month)[1]
        prev_month_days = monthrange(self.year, self.month - 1)[1] if self.month > 1 else monthrange(self.year - 1, 12)[1]

        day_num = 0
        for row in range(6):
            for col in range(7):
                idx = row * 7 + col
                if idx < first_weekday:
                    d = date(self.year, self.month - 1, prev_month_days - first_weekday + idx + 1) if self.month > 1 \
                        else date(self.year - 1, 12, prev_month_days - first_weekday + idx + 1)
                    in_month = False
                elif day_num < days_in_month:
                    day_num += 1
                    d = date(self.year, self.month, day_num)
                    in_month = True
                else:
                    d = date(self.year, self.month + 1, day_num - days_in_month + 1) if self.month < 12 \
                        else date(self.year + 1, 1, day_num - days_in_month + 1)
                    in_month = False

                day_events = events_by_day.get(d.isoformat(), [])
                cell = DayCell(d, day_events, in_month)
                if d == self.selected_date:
                    cell._selected = True
                    cell.setObjectName("dayCellSelected")
                cell.clicked.connect(self._on_day_clicked)
                self._grid.addWidget(cell, row, col)

    def _expand_event_dates(self, ev: Event) -> list[date]:
        """日历上只标记开始日与结束日，避免长期展览刷满整月。"""
        try:
            start = datetime.strptime(ev.start_date, "%Y-%m-%d").date()
        except ValueError:
            return []
        dates = [start]
        if ev.end_date:
            try:
                end = datetime.strptime(ev.end_date, "%Y-%m-%d").date()
                if end != start:
                    dates.append(end)
            except ValueError:
                pass
        return dates

    def _on_day_clicked(self, d: date):
        self.selected_date = d
        if d.year != self.year or d.month != self.month:
            self.year, self.month = d.year, d.month
            self.monthChanged.emit(self.year, self.month)
        self.render()
        self.dateSelected.emit(d)

    def prev_month(self):
        if self.month == 1:
            self.year -= 1
            self.month = 12
        else:
            self.month -= 1
        self.monthChanged.emit(self.year, self.month)
        self.render()

    def next_month(self):
        if self.month == 12:
            self.year += 1
            self.month = 1
        else:
            self.month += 1
        self.monthChanged.emit(self.year, self.month)
        self.render()

    def goto_today(self):
        self.year, self.month = self.today.year, self.today.month
        self.selected_date = self.today
        self.monthChanged.emit(self.year, self.month)
        self.render()
        self.dateSelected.emit(self.today)
