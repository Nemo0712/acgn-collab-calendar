"""主窗口：A 活动资讯 / B 活动日历 / C 自选日历 三板块结构。"""
from __future__ import annotations

import html
import sys
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import Qt, QSettings, QThread, Signal, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QSystemTrayIcon,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from models import Event  # noqa: E402
from calendar_sync import SystemCalendarSync, export_ics, is_supported as cal_supported  # noqa: E402
from reminder.notifier import ReminderEngine, send_test_notification  # noqa: E402
from scrapers.aggregate import refresh_store  # noqa: E402
from scrapers.seed import load_seed_events  # noqa: E402
from storage import EventStore  # noqa: E402

from .calendar_widget import CalendarWidget  # noqa: E402
from .color_picker import ColorPickerDialog  # noqa: E402
from .detail_dialog import DetailDialog  # noqa: E402
from .event_list import EventListWidget  # noqa: E402
from .filter_panel import FilterPanel  # noqa: E402
from .nav_sidebar import NavSidebar  # noqa: E402
from .theme import ThemeManager  # noqa: E402


class RefreshWorker(QThread):
    """后台刷新数据线程。"""

    finishedSignal = Signal(dict)
    errorSignal = Signal(str)

    def __init__(self, store: EventStore, parent=None):
        super().__init__(parent)
        self.store = store

    def run(self):
        try:
            result = refresh_store(
                self.store,
                use_bilibili=True,
                use_seed=True,
                bilibili_pages=2,
                bilibili_enrich=6,
            )
            self.finishedSignal.emit(result)
        except Exception as e:
            self.errorSignal.emit(str(e))


class SectionHeader(QWidget):
    """板块标题栏。"""

    def __init__(self, title: str, desc: str, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        t = QLabel(title)
        t.setObjectName("sectionHeader")
        d = QLabel(desc)
        d.setObjectName("sectionDesc")
        lay.addWidget(t)
        lay.addWidget(d)


class MainWindow(QMainWindow):
    """三板块主窗口。"""

    def __init__(self):
        super().__init__()
        self.store = EventStore()
        self.all_events: list[Event] = []
        self.section_a_events: list[Event] = []
        self.section_b_events: list[Event] = []
        self.section_c_events: list[Event] = []
        self.selected_date_b: date | None = None
        self.selected_date_c: date | None = None
        self.cal_sync = SystemCalendarSync() if cal_supported() else None
        self.theme = ThemeManager(self)

        self.setWindowTitle("二次元联名日历")
        self.resize(1400, 900)
        self.setMinimumSize(1150, 720)

        self._build_ui()
        self._setup_reminder()
        self._setup_tray()
        self.setStyleSheet(self.theme.qss())
        self.theme.themeChanged.connect(self._on_theme_changed)
        self._update_accent_button()

        self._load_events()
        QTimer.singleShot(300, self._auto_refresh_if_empty)

    # ================= UI 构建 =================

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        # 左侧导航
        self.nav = NavSidebar()
        self.nav.setFixedWidth(180)
        self.nav.navChanged.connect(self._on_nav_changed)
        body.addWidget(self.nav)

        # 右侧 stacked 板块
        self.stacked = QStackedWidget()
        self.page_a = self._build_section_a()
        self.page_b = self._build_section_b()
        self.page_c = self._build_section_c()
        self.stacked.addWidget(self.page_a)
        self.stacked.addWidget(self.page_b)
        self.stacked.addWidget(self.page_c)
        body.addWidget(self.stacked, stretch=1)

        root.addLayout(body, stretch=1)

        self.progress = QProgressBar()
        self.progress.setMaximumHeight(4)
        self.progress.setTextVisible(False)
        self.progress.hide()
        root.addWidget(self.progress)
        self.statusBar().showMessage("就绪 · 数据来自 B站会员购与公开联名资讯")

    def _build_header(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("headerBar")
        bar.setFixedHeight(64)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(18, 0, 18, 0)

        title_box = QVBoxLayout()
        title = QLabel("二次元联名日历")
        title.setObjectName("appTitle")
        subtitle = QLabel("自动追踪联名活动 · 不错过每一次心动联动")
        subtitle.setObjectName("appSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        lay.addLayout(title_box)
        lay.addStretch()

        self.refresh_btn = QPushButton("更新活动")
        self.refresh_btn.setObjectName("headerBtn")
        self.refresh_btn.clicked.connect(self._refresh)
        lay.addWidget(self.refresh_btn)

        test_btn = QPushButton("测试提醒")
        test_btn.setObjectName("headerBtn")
        test_btn.clicked.connect(self._test_notification)
        lay.addWidget(test_btn)

        # 主题色选择（当前色以小色块呈现）
        self.accent_btn = QPushButton(" 主题色")
        self.accent_btn.setObjectName("accentBtn")
        self.accent_btn.setToolTip("选择预设主题色或自定义颜色")
        self.accent_btn.clicked.connect(self._choose_accent)
        lay.addWidget(self.accent_btn)

        # 主题切换：文案显示将要切换到的模式
        self.theme_btn = QPushButton(self.theme.button_text())
        self.theme_btn.setObjectName("themeBtn")
        self.theme_btn.setToolTip("切换浅色 / 深色模式")
        self.theme_btn.clicked.connect(self.theme.toggle)
        lay.addWidget(self.theme_btn)

        about_btn = QPushButton("关于")
        about_btn.setObjectName("headerBtn")
        about_btn.clicked.connect(self._show_about)
        lay.addWidget(about_btn)
        return bar

    # ---------- A 板块：活动资讯 ----------
    def _build_section_a(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        lay.addWidget(SectionHeader("活动资讯", "浏览所有联名活动，用左侧条件筛选，点 ☆ 加入自选日历"))

        content = QHBoxLayout()
        content.setSpacing(12)

        # 筛选面板
        self.filter_a = FilterPanel()
        self.filter_a.setFixedWidth(210)
        self.filter_a.filtersChanged.connect(lambda: self._apply_filters_a())
        content.addWidget(self.filter_a)

        # 活动列表
        self.list_a = EventListWidget()
        self.list_a.detailRequested.connect(self._show_detail)
        content.addWidget(self.list_a, stretch=1)

        lay.addLayout(content, stretch=1)

        # 底部统计条
        bar = QHBoxLayout()
        self.count_a = QLabel("")
        self.count_a.setObjectName("hintLabel")
        bar.addWidget(self.count_a)
        bar.addStretch()
        lay.addLayout(bar)
        return page

    # ---------- B 板块：活动日历 ----------
    def _build_section_b(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        lay.addWidget(SectionHeader("活动日历", "全部活动的时间轴，标记起止日；点某天查看当日活动"))

        content = QHBoxLayout()
        content.setSpacing(12)

        # 左：日历 + 当日列表
        left = QWidget()
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(0, 0, 0, 0)
        left_lay.setSpacing(8)

        self.calendar_b = CalendarWidget()
        self.calendar_b.dateSelected.connect(self._on_date_b)
        left_lay.addWidget(self.calendar_b, stretch=3)

        day_header = QHBoxLayout()
        self.list_b_title = QLabel("当日活动")
        self.list_b_title.setObjectName("sectionTitle")
        day_header.addWidget(self.list_b_title)
        day_header.addStretch()
        self.count_b = QLabel("")
        self.count_b.setObjectName("hintLabel")
        day_header.addWidget(self.count_b)
        left_lay.addLayout(day_header)

        self.list_b = EventListWidget()
        self.list_b.detailRequested.connect(self._show_detail)
        left_lay.addWidget(self.list_b, stretch=2)
        content.addWidget(left, stretch=1)

        # 右：筛选面板
        self.filter_b = FilterPanel()
        self.filter_b.setFixedWidth(210)
        self.filter_b.filtersChanged.connect(lambda: self._apply_filters_b())
        content.addWidget(self.filter_b)

        lay.addLayout(content, stretch=1)
        return page

    # ---------- C 板块：自选日历 ----------
    def _build_section_c(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        header_row = QHBoxLayout()
        header_row.addWidget(SectionHeader("自选日历", "我收藏的活动 · 到点自动提醒（桌面通知 + 应用内）"))
        header_row.addStretch()
        self.c_stats = QLabel("")
        self.c_stats.setObjectName("statValue")
        header_row.addWidget(self.c_stats)
        lay.addLayout(header_row)

        # 系统日历操作栏
        action_bar = QHBoxLayout()
        action_bar.setSpacing(8)
        self.import_syscal_btn = QPushButton("导入到系统日历")
        self.import_syscal_btn.setObjectName("primaryBtn")
        self.import_syscal_btn.setToolTip("将 C 板块收藏的活动写入 Windows 日历的专用日历")
        self.import_syscal_btn.clicked.connect(self._import_to_system_calendar)
        action_bar.addWidget(self.import_syscal_btn)

        self.remove_syscal_btn = QPushButton("取消导入")
        self.remove_syscal_btn.setToolTip("仅删除本应用导入的活动，不影响原有日程")
        self.remove_syscal_btn.clicked.connect(self._remove_from_system_calendar)
        action_bar.addWidget(self.remove_syscal_btn)

        export_btn = QPushButton("导出 .ics")
        export_btn.setToolTip("导出为标准 .ics 文件，可导入任意日历应用")
        export_btn.clicked.connect(self._export_ics)
        action_bar.addWidget(export_btn)

        self.import_status = QLabel("")
        self.import_status.setObjectName("hintLabel")
        action_bar.addWidget(self.import_status)
        action_bar.addStretch()
        lay.addLayout(action_bar)

        if not cal_supported():
            self.import_syscal_btn.setEnabled(False)
            self.remove_syscal_btn.setEnabled(False)
            self.import_status.setText("当前系统不支持系统日历同步，可用 .ics 导出")

        content = QHBoxLayout()
        content.setSpacing(12)

        # 左：月历 + 收藏列表
        left = QWidget()
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(0, 0, 0, 0)
        left_lay.setSpacing(8)

        self.calendar_c = CalendarWidget()
        self.calendar_c.dateSelected.connect(self._on_date_c)
        left_lay.addWidget(self.calendar_c, stretch=3)

        fav_header = QHBoxLayout()
        self.list_c_title = QLabel("我的收藏")
        self.list_c_title.setObjectName("sectionTitle")
        fav_header.addWidget(self.list_c_title)
        fav_header.addStretch()
        self.count_c = QLabel("")
        self.count_c.setObjectName("hintLabel")
        fav_header.addWidget(self.count_c)
        left_lay.addLayout(fav_header)

        self.list_c = EventListWidget()
        self.list_c.detailRequested.connect(self._show_detail)
        left_lay.addWidget(self.list_c, stretch=2)
        content.addWidget(left, stretch=1)

        # 右：提醒中心 + 统计
        right = QWidget()
        right.setFixedWidth(260)
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(0, 0, 0, 0)
        right_lay.setSpacing(10)
        right_lay.addWidget(self._build_stats_box(), stretch=0)
        right_lay.addWidget(self._build_reminder_box(), stretch=1)
        content.addWidget(right)

        lay.addLayout(content, stretch=1)
        return page

    def _build_stats_box(self) -> QWidget:
        box = QWidget()
        box.setObjectName("statsBox")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(12, 10, 12, 10)
        title = QLabel("数据概览")
        title.setObjectName("sectionTitle")
        lay.addWidget(title)
        row = QHBoxLayout()
        col1 = QVBoxLayout()
        self.total_label = QLabel("0")
        self.total_label.setObjectName("statValue")
        l1 = QLabel("活动总数")
        l1.setObjectName("statLabel")
        col1.addWidget(self.total_label)
        col1.addWidget(l1)
        col2 = QVBoxLayout()
        self.fav_label = QLabel("0")
        self.fav_label.setObjectName("statValue")
        l2 = QLabel("我的收藏")
        l2.setObjectName("statLabel")
        col2.addWidget(self.fav_label)
        col2.addWidget(l2)
        row.addLayout(col1)
        row.addLayout(col2)
        lay.addLayout(row)
        self.update_time = QLabel("尚未更新")
        self.update_time.setObjectName("hintLabel")
        lay.addWidget(self.update_time)
        return box

    def _build_reminder_box(self) -> QWidget:
        box = QWidget()
        box.setObjectName("reminderBox")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(12, 10, 12, 10)
        title = QLabel("提醒中心")
        title.setObjectName("sectionTitle")
        lay.addWidget(title)
        self.reminder_browser = QTextBrowser()
        self.reminder_browser.setObjectName("reminderBrowser")
        self.reminder_browser.setPlaceholderText(
            "暂无提醒。\n\n在 A/B 板块收藏活动后，于详情中设置提醒时间，到点会在这里显示并弹出桌面通知。"
        )
        lay.addWidget(self.reminder_browser)
        clear_btn = QPushButton("清空提醒记录")
        clear_btn.clicked.connect(self._clear_reminders)
        lay.addWidget(clear_btn)
        return box

    # ================= 提醒 & 托盘 =================

    def _setup_reminder(self):
        self.reminder_engine = ReminderEngine(self.store, parent=self)
        self.reminder_engine.reminderTriggered.connect(self._on_reminder)
        self.reminder_engine.start()

    def _setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(self)
        self.tray.setToolTip("二次元联名日历")
        self._update_tray_icon()
        menu = QMenu()
        menu.addAction("打开日历", self.show)
        menu.addAction("更新活动", self._refresh)
        menu.addSeparator()
        self.theme_action = menu.addAction("切换浅色 / 深色", self.theme.toggle)
        menu.addAction("选择主题色…", self._choose_accent)
        menu.addSeparator()
        menu.addAction("关于与许可", self._show_about)
        menu.addAction("退出", self._quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _update_tray_icon(self):
        """托盘图标跟随主题重绘（MIUI 风格：纯色底 + 简洁字形）。"""
        if not hasattr(self, "tray"):
            return
        try:
            from PySide6.QtGui import QPainter, QPixmap, QColor, QFont
            pix = QPixmap(64, 64)
            pix.fill(QColor(self.theme.color("accent")))
            p = QPainter(pix)
            p.setFont(QFont("Microsoft YaHei", 32, QFont.Bold))
            p.setPen(QColor(self.theme.color("on_accent")))
            p.drawText(pix.rect(), Qt.AlignCenter, "日")
            p.end()
            self.tray.setIcon(QIcon(pix))
        except Exception:
            pass

    # ================= 数据加载与筛选 =================

    def _load_events(self):
        self.all_events = self.store.get_all()
        ips = sorted({e.ip_work for e in self.all_events if e.ip_work and e.ip_work != "其他"})
        brands = sorted({e.brand_partner for e in self.all_events if e.brand_partner})
        cities = sorted({e.city for e in self.all_events if e.city})
        self.filter_a.update_options(ips, brands, cities)
        self.filter_b.update_options(ips, brands, cities)
        self._apply_filters_a()
        self._apply_filters_b()
        self._apply_filters_c()
        self._update_stats()

    def _filtered_by(self, panel: FilterPanel) -> list[Event]:
        f = panel.get_filters()
        events = self.all_events
        if f["fav_only"]:
            events = [e for e in events if e.favorite]
        if f["region"]:
            events = [e for e in events if e.region_scope == f["region"]]
        if f["activity"]:
            events = [e for e in events if e.category == f["activity"]]
        if f["product"]:
            events = [e for e in events if e.product_type == f["product"]]
        if f["ip"]:
            events = [e for e in events if f["ip"] in e.ip_work]
        if f["brand"]:
            events = [e for e in events if f["brand"] in e.brand_partner]
        if f["city"]:
            events = [e for e in events if f["city"] in e.city]
        if f["keyword"]:
            kw = f["keyword"].lower()
            events = [
                e for e in events
                if kw in e.title.lower() or kw in e.ip_work.lower()
                or kw in e.brand_partner.lower() or kw in e.description.lower()
            ]
        return events

    def _apply_filters_a(self):
        self.section_a_events = self._filtered_by(self.filter_a)
        self.list_a.set_events(
            self.section_a_events,
            on_favorite_changed=self._toggle_favorite,
            on_detail=self._show_detail,
        )
        self.count_a.setText(f"共 {len(self.section_a_events)} 条活动 · ☆ 加入自选")

    def _apply_filters_b(self):
        events = self._filtered_by(self.filter_b)
        self.section_b_events = events
        self.calendar_b.set_events(events)
        # 当日列表
        if self.selected_date_b:
            day_events = [e for e in events if self._event_on_date(e, self.selected_date_b)]
            self.list_b_title.setText(f"{self.selected_date_b.strftime('%m月%d日')} 的活动")
        else:
            day_events = events[:30]  # 默认显示最近 30 条
            self.list_b_title.setText("近期活动（点日历看某天）")
        self.list_b.set_events(
            day_events,
            on_favorite_changed=self._toggle_favorite,
            on_detail=self._show_detail,
        )
        self.count_b.setText(f"{len(day_events)} 条")

    def _apply_filters_c(self):
        events = [e for e in self.all_events if e.favorite]
        self.section_c_events = events
        self.calendar_c.set_events(events)
        if self.selected_date_c:
            day_events = [e for e in events if self._event_on_date(e, self.selected_date_c)]
            self.list_c_title.setText(f"{self.selected_date_c.strftime('%m月%d日')} 的自选")
        else:
            day_events = events
            self.list_c_title.setText("我的收藏")
        self.list_c.set_events(
            day_events,
            on_favorite_changed=self._toggle_favorite,
            on_detail=self._show_detail,
        )
        self.count_c.setText(f"{len(events)} 条收藏")
        self.c_stats.setText(str(len(events)))
        self._refresh_import_status()

    @staticmethod
    def _event_on_date(ev: Event, d: date) -> bool:
        try:
            start = datetime.strptime(ev.start_date, "%Y-%m-%d").date()
        except (ValueError, TypeError):
            return False
        if not ev.end_date:
            return start == d
        try:
            end = datetime.strptime(ev.end_date, "%Y-%m-%d").date()
        except ValueError:
            return start == d
        return start <= d <= end

    def _update_stats(self):
        self.total_label.setText(str(self.store.count()))
        self.fav_label.setText(str(self.store.count_favorites()))
        self.update_time.setText(f"更新于 {datetime.now().strftime('%H:%M')}")

    def _refresh_import_status(self):
        """刷新系统日历导入状态显示。"""
        if not cal_supported():
            return
        imported = self.store.get_imported_ids()
        n = len(imported)
        fav_n = len([e for e in self.all_events if e.favorite])
        if n == 0:
            self.import_status.setText(f"未导入 · 已收藏 {fav_n} 条")
            self.remove_syscal_btn.setEnabled(False)
        else:
            self.import_status.setText(f"✓ 已导入 {n} 条到系统日历")
            self.remove_syscal_btn.setEnabled(True)

    # ================= 系统日历导入/取消导入 =================

    def _confirm_calendar_permission(self) -> bool:
        """首次导入前说明 Windows 日历权限范围，用户确认后才请求授权。"""
        settings = QSettings("ACGNCalendar", "Privacy")
        if settings.value("calendar_permission_notice_shown", False, type=bool):
            return True
        box = QMessageBox(self)
        box.setWindowTitle("日历访问权限说明")
        box.setIcon(QMessageBox.Information)
        box.setText("首次导入时，Windows 会请求「日历访问权限」。")
        box.setInformativeText(
            "本应用仅会写入自己创建的独立日历「二次元联名日历」，\n"
            "不会读取、修改或删除你原有的任何日历与日程。\n\n"
            "日历数据不会被上传；取消导入时只删除本应用写入的日程。\n"
            "如不希望授予该权限，可直接使用「导出 .ics」。"
        )
        box.setStandardButtons(QMessageBox.Ok | QMessageBox.Cancel)
        box.setDefaultButton(QMessageBox.Ok)
        reply = box.exec()
        if reply == QMessageBox.Ok:
            settings.setValue("calendar_permission_notice_shown", True)
            return True
        return False

    def _import_to_system_calendar(self):
        """把 C 板块收藏活动导入系统日历专用日历。"""
        if not self.cal_sync:
            QMessageBox.warning(self, "不可用", "当前系统不支持系统日历同步。")
            return
        events = [e for e in self.all_events if e.favorite]
        if not events:
            QMessageBox.information(self, "导入", "请先在 A/B 板块收藏活动（☆），再导入。")
            return

        # 只导入尚未导入的活动（幂等）
        imported_ids = self.store.get_imported_ids()
        to_import = [e for e in events if e.id not in imported_ids]
        if not to_import:
            QMessageBox.information(self, "导入", "收藏的活动都已导入，无需重复导入。")
            return

        if not self._confirm_calendar_permission():
            return

        reply = QMessageBox.question(
            self, "导入到系统日历",
            f"将 {len(to_import)} 条收藏活动导入 Windows 日历？\n\n"
            "• 活动会写入本应用专用的「二次元联名日历」\n"
            "• 不会影响你原有的任何日历和日程\n"
            "• 可随时用「取消导入」清除",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        self.statusBar().showMessage("正在导入系统日历…")
        try:
            mapping = self.cal_sync.import_events(to_import)
            for eid, local_id in mapping.items():
                self.store.set_system_cal_id(eid, local_id)
            self._refresh_import_status()
            self.statusBar().showMessage(
                f"✓ 已导入 {len(mapping)} 条活动到系统日历", 5000
            )
            QMessageBox.information(
                self, "导入完成",
                f"成功导入 {len(mapping)} 条活动到 Windows 日历的「二次元联名日历」。\n"
                "打开 Windows 日历即可看到。",
            )
        except Exception as e:
            QMessageBox.warning(self, "导入失败", f"导入系统日历出错：\n{e}")

    def _remove_from_system_calendar(self):
        """取消导入：只删除本应用导入的活动，绝不碰原有日程。"""
        if not self.cal_sync:
            return
        imported_ids = self.store.get_imported_ids()
        if not imported_ids:
            QMessageBox.information(self, "取消导入", "当前没有已导入的活动。")
            return

        reply = QMessageBox.question(
            self, "取消导入",
            f"将删除本应用导入的 {len(imported_ids)} 条系统日历活动。\n\n"
            "⚠️ 只会删除「二次元联名日历」中由本应用创建的活动，\n"
            "你原有的日历、日程、提醒完全不会被触碰。\n\n"
            "确定继续吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,  # 默认选"否"，防误操作
        )
        if reply != QMessageBox.Yes:
            return

        try:
            local_ids = list(imported_ids.values())
            deleted = self.cal_sync.delete_by_ids(local_ids)
            self.store.clear_all_system_cal_ids()
            self._refresh_import_status()
            self.statusBar().showMessage(f"✓ 已取消导入 {deleted} 条活动", 5000)
            QMessageBox.information(
                self, "取消导入完成",
                f"已删除 {deleted} 条由本应用导入的日历活动。\n"
                "你的原有日历和日程未受影响。",
            )
        except Exception as e:
            QMessageBox.warning(self, "取消导入失败", f"删除系统日历活动出错：\n{e}")

    def _export_ics(self):
        """导出收藏活动为 .ics 文件。"""
        events = [e for e in self.all_events if e.favorite]
        if not events:
            QMessageBox.information(self, "导出", "请先收藏活动再导出。")
            return
        if any(e.note.strip() for e in events):
            reply = QMessageBox.question(
                self, "导出提示",
                "检测到部分活动包含你填写的备注。\n\n"
                "备注会随 .ics 文件一并导出。若把文件分享给他人，"
                "备注中的个人信息可能泄露。\n\n是否继续导出？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if reply != QMessageBox.Yes:
                return
        path, _ = QFileDialog.getSaveFileName(
            self, "导出 .ics", "二次元联名日历.ics", "日历文件 (*.ics)"
        )
        if not path:
            return
        try:
            n = export_ics(events, path)
            self.statusBar().showMessage(f"✓ 已导出 {n} 条活动到 {path}", 5000)
            QMessageBox.information(
                self, "导出完成",
                f"已导出 {n} 条活动到：\n{path}\n\n双击该文件可导入任意日历应用。\n"
                "文件包含你填写的备注，请谨慎分享。",
            )
        except Exception as e:
            QMessageBox.warning(self, "导出失败", f"导出 .ics 出错：\n{e}")

    # ================= 事件处理 =================

    def _on_nav_changed(self, key: str):
        idx = {"A": 0, "B": 1, "C": 2}.get(key, 0)
        self.stacked.setCurrentIndex(idx)
        if key == "C":
            self._apply_filters_c()

    def _on_date_b(self, d: date):
        self.selected_date_b = d
        self._apply_filters_b()

    def _on_date_c(self, d: date):
        self.selected_date_c = d
        self._apply_filters_c()

    def _toggle_favorite(self, event_id: str):
        ev = self.store.get(event_id)
        if not ev:
            return
        new_val = not ev.favorite
        self.store.set_favorite(event_id, new_val)
        self.statusBar().showMessage(
            f"{'★ 已加入自选日历（C板块）' if new_val else '☆ 已移出自选日历'}：{ev.title[:30]}", 3500
        )
        self._load_events()

    def _show_detail(self, event_id: str):
        ev = self.store.get(event_id)
        if not ev:
            return
        dlg = DetailDialog(ev, self)
        if dlg.exec():
            result = dlg.get_result()
            self.store.set_favorite(event_id, result["favorite"])
            self.store.set_reminder(event_id, result["reminder_minutes"])
            self.store.set_note(event_id, result["note"])
            self._load_events()
            self.statusBar().showMessage("✓ 已保存活动设置", 3000)

    def _refresh(self):
        if hasattr(self, "_worker") and self._worker and self._worker.isRunning():
            return
        self.refresh_btn.setEnabled(False)
        self.progress.setRange(0, 0)
        self.progress.show()
        self.statusBar().showMessage("正在更新活动数据…")
        self._worker = RefreshWorker(self.store, self)
        self._worker.finishedSignal.connect(self._on_refresh_done)
        self._worker.errorSignal.connect(self._on_refresh_error)
        self._worker.start()

    def _on_refresh_done(self, result: dict):
        self.progress.hide()
        self.refresh_btn.setEnabled(True)
        self._load_events()
        self.statusBar().showMessage(
            f"✓ 更新完成：采集 {result['collected']} 条，当前共 {result['total']} 条活动", 5000
        )

    def _on_refresh_error(self, err: str):
        self.progress.hide()
        self.refresh_btn.setEnabled(True)
        self.statusBar().showMessage(f"✗ 更新失败：{err}", 5000)
        QMessageBox.warning(self, "更新失败", f"数据更新出错：\n{err}")

    def _auto_refresh_if_empty(self):
        if self.store.count() == 0:
            self._refresh()

    def _on_reminder(self, ev: Event):
        self._render_reminders()
        self.statusBar().showMessage(f"提醒：{ev.title[:40]}", 8000)
        if hasattr(self, "tray"):
            self.tray.showMessage(
                "联名活动提醒", f"{ev.title[:30]}\n{ev.date_label}",
                QSystemTrayIcon.Information, 8000,
            )

    def _render_reminders(self):
        p = self.theme.palette()
        reminders = self.reminder_engine.get_in_app_reminders()
        if not reminders:
            self.reminder_browser.setHtml(
                f"<p style='color:{p['text_tertiary']};'>暂无提醒。<br><br>在 A/B 板块收藏活动并设置提醒时间后，"
                "到点会在这里显示并弹出桌面通知。</p>"
            )
            return
        parts = []
        for r in reminders:
            title = html.escape(str(r["title"]))
            message = html.escape(str(r["message"]))
            parts.append(
                f"<div style='border-left:3px solid {p['accent']}; padding:6px 8px; margin:6px 0; "
                f"background:{p['accent_soft']}; border-radius:2px;'>"
                f"<div style='font-size:10px; color:{p['text_tertiary']};'>{r['time']}</div>"
                f"<div style='font-size:11px; color:{p['text']}; font-weight:bold;'>{title}</div>"
                f"<div style='font-size:10px; color:{p['text_secondary']};'>{message}</div>"
                "</div>"
            )
        self.reminder_browser.setHtml("".join(parts))

    def _on_theme_changed(self):
        """主题模式或主题色变化：替换 QSS，并重绘依赖主题色的 HTML、图标、按钮。"""
        self.setStyleSheet(self.theme.qss())
        self.theme_btn.setText(self.theme.button_text())
        self._update_accent_button()
        self._render_reminders()
        self._update_tray_icon()
        self.statusBar().showMessage(
            f"主题已更新 · {self.theme.accent_hex} · "
            f"{'深色' if self.theme.is_dark else '浅色'}模式", 3000
        )

    def _update_accent_button(self):
        """顶栏主题色按钮左侧的小色块跟随当前主题色。"""
        if not hasattr(self, "accent_btn"):
            return
        self.accent_btn.setStyleSheet(
            f"border-left: 4px solid {self.theme.accent_hex};"
        )

    def _choose_accent(self):
        """打开主题色选择器，确认后应用。"""
        dlg = ColorPickerDialog(self.theme.accent_hex, self)
        if dlg.exec():
            self.theme.set_accent(dlg.selected_color())

    def _clear_reminders(self):
        self.reminder_engine.clear_in_app_reminders()
        self._render_reminders()

    def _test_notification(self):
        ok = send_test_notification()
        msg = "测试通知已发送，请查看屏幕右下角。" if ok else "桌面通知不可用，提醒仍会在应用内显示。"
        QMessageBox.information(self, "提醒测试", msg)

    def _show_about(self):
        p = self.theme.palette()
        QMessageBox.about(
            self,
            "关于与许可",
            "<h3>二次元联名日历 · 三板块版</h3>"
            "<p><b>A 活动资讯</b>：发现联名活动，多维筛选</p>"
            "<p><b>B 活动日历</b>：全部活动的时间轴</p>"
            "<p><b>C 自选日历</b>：我的收藏与提醒</p>"
            f"<p style='color:{p['text_secondary']};'>"
            "数据源：B站会员购公开页面 · 公开联名资讯<br>"
            "数据仅作个人查阅，版权归原权利人；品牌与 IP 名称仅作指示性说明，"
            "不代表授权或合作关系。<br>"
            "基于开源项目 anime-con-radar 改造（MIT），"
            "第三方许可详见项目根目录 THIRD_PARTY_NOTICES.md。</p>"
            f"<p style='color:{p['text_tertiary']};'>"
            "无账号、无上传、无埋点，数据仅保存在本机。软件按「现状」提供。</p>",
        )

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.show()
            self.raise_()

    def _quit(self):
        self.reminder_engine.stop()
        if hasattr(self, "tray"):
            self.tray.hide()
        QApplication.instance().quit()

    def closeEvent(self, event):
        if hasattr(self, "tray") and self.tray.isVisible():
            event.ignore()
            self.hide()
            self.tray.showMessage(
                "二次元联名日历", "应用已最小化到托盘，双击图标可重新打开。",
                QSystemTrayIcon.Information, 3000,
            )
        else:
            self.reminder_engine.stop()
            event.accept()
