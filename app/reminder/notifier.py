"""提醒模块：Windows 桌面通知 + 应用内提醒中心。

用 QTimer 定时检查收藏活动的提醒时间，到点触发通知。
"""
from __future__ import annotations

from datetime import datetime, timedelta

from PySide6.QtCore import QObject, QTimer, Signal

from models import Event
from storage import EventStore


class ReminderEngine(QObject):
    """提醒引擎：定时检查并触发提醒。"""

    reminderTriggered = Signal(object)  # Event

    def __init__(self, store: EventStore, parent=None, check_interval_ms: int = 60_000):
        super().__init__(parent)
        self.store = store
        self._timer = QTimer(self)
        self._timer.setInterval(check_interval_ms)
        self._timer.timeout.connect(self.check)
        self._in_app_reminders: list[dict] = []

    def start(self):
        self._timer.start()
        # 启动时立即检查一次
        QTimer.singleShot(2000, self.check)

    def stop(self):
        self._timer.stop()

    def check(self):
        """检查是否有到点的提醒。"""
        now = datetime.now()
        candidates = self.store.get_reminder_candidates()
        for ev in candidates:
            if ev.reminder_minutes <= 0:
                continue
            if not ev.start_date:
                continue
            try:
                event_dt = datetime.strptime(ev.start_date, "%Y-%m-%d")
            except ValueError:
                continue
            # 提醒时间点 = 事件时间 - 提前量
            remind_at = event_dt - timedelta(minutes=ev.reminder_minutes)
            if now >= remind_at:
                # 触发提醒
                self.store.mark_reminded(ev.id)
                ev.reminded = True
                self._add_in_app(ev)
                self.reminderTriggered.emit(ev)
                self._send_desktop(ev)

    def _add_in_app(self, ev: Event):
        self._in_app_reminders.append({
            "time": datetime.now().strftime("%H:%M"),
            "title": ev.title,
            "message": f"{ev.date_label} · {ev.city or ev.region_scope}",
        })
        # 只保留最近 50 条
        self._in_app_reminders = self._in_app_reminders[-50:]

    def get_in_app_reminders(self) -> list[dict]:
        return list(reversed(self._in_app_reminders))

    def clear_in_app_reminders(self):
        self._in_app_reminders.clear()

    def _send_desktop(self, ev: Event):
        """发送 Windows 桌面通知。"""
        try:
            from winotify import Notification, audio
            toast = Notification(
                app_id="二次元联名日历",
                title=f"⏰ 联名活动提醒：{ev.title[:30]}",
                msg=f"{ev.date_label} · {ev.city or ev.region_scope}\n{ev.tag_summary}",
                duration="long",
            )
            toast.set_audio(audio.Default, loop=False)
            toast.add_actions(
                label="查看详情",
                launch=ev.ticket_url or "https://show.bilibili.com/",
            )
            toast.show()
        except Exception as e:
            # 桌面通知失败不影响应用内提醒
            print(f"[提醒] 桌面通知失败: {e}")


def send_test_notification():
    """发送测试通知（供 GUI 设置页调用）。"""
    try:
        from winotify import Notification, audio
        toast = Notification(
            app_id="二次元联名日历",
            title="🎉 通知测试成功",
            msg="你将会在这里收到联名活动的提醒。",
            duration="short",
        )
        toast.set_audio(audio.Default, loop=False)
        toast.show()
        return True
    except Exception as e:
        print(f"[提醒] 测试通知失败: {e}")
        return False
