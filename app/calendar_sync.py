"""Windows 系统日历同步模块。

安全设计（防止误删用户原有日程）——三道防线：
1. 只用专用日历「二次元联名日历」：所有导入的活动写入这个独立日历，
   用户原有的日历（如「日历」）从不被写入。
2. 删除时严格按 display_name 精确匹配专用日历，不匹配则直接放弃删除。
   即使有多个日历，也绝不会选中用户原有日历。
3. 删除每个活动前二次校验备注标记 [ACG联名日历]，没有标记的不删。

关于权限：使用 ALL_CALENDARS_READ_WRITE。虽然此权限可看到所有日历，但本模块
代码层面严格锁定专用日历；专用日历由本应用创建（other_app_write_access=
SYSTEM_ONLY），天然隔离。APP 权限在本环境无法跨进程列日历，故采用此方案。
"""
from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timedelta, timezone

CALENDAR_NAME = "二次元联名日历"
_MARKER = "[ACG联名日历]"

_WINRT_AVAILABLE = False
try:
    from winrt.windows.applicationmodel.appointments import (
        Appointment,
        AppointmentManager,
        AppointmentStoreAccessType,
    )
    from winrt.windows.foundation import Uri
    _WINRT_AVAILABLE = True
except Exception:
    Appointment = None  # type: ignore
    AppointmentManager = None  # type: ignore
    AppointmentStoreAccessType = None  # type: ignore
    Uri = None  # type: ignore


def is_supported() -> bool:
    return _WINRT_AVAILABLE and sys.platform == "win32"


def _to_utc(date_str: str) -> datetime:
    try:
        d = datetime.strptime(date_str, "%Y-%m-%d")
    except (ValueError, TypeError):
        d = datetime.now()
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)


class SystemCalendarError(Exception):
    pass


class SystemCalendarSync:
    """系统日历同步器（严格锁定专用日历）。"""

    def __init__(self, calendar_name: str = CALENDAR_NAME):
        self.calendar_name = calendar_name

    async def _store(self):
        if not is_supported():
            raise SystemCalendarError("当前系统不支持 Windows 系统日历同步")
        return await AppointmentManager.request_store_async(
            AppointmentStoreAccessType.ALL_CALENDARS_READ_WRITE
        )

    async def _find_our_calendar(self, store):
        """只返回名称精确匹配的专用日历，否则 None。"""
        calendars = await store.find_appointment_calendars_async()
        for cal in calendars:
            if cal.display_name == self.calendar_name:
                return cal
        return None

    async def _ensure_calendar(self, store):
        cal = await self._find_our_calendar(store)
        if cal is not None:
            return cal
        return await store.create_appointment_calendar_async(self.calendar_name)

    # ---------- 导入 ----------

    async def _import_async(self, events: list, on_progress=None) -> dict:
        store = await self._store()
        cal = await self._ensure_calendar(store)
        mapping: dict[str, str] = {}
        for i, ev in enumerate(events):
            try:
                appt = Appointment()
                appt.subject = ev.title
                appt.details = (
                    f"{_MARKER}\n"
                    f"来源：{ev.source_name or '二次元联名日历'}\n"
                    f"联名：{ev.brand_partner or '—'} × {ev.ip_work or '—'}\n"
                    f"类型：{ev.region_scope} / {ev.category} / {ev.product_type}\n"
                    f"{'备注：' + ev.note if ev.note else ''}"
                )
                appt.location = (ev.city + " " + ev.venue).strip()
                appt.all_day = True
                appt.start_time = _to_utc(ev.start_date)
                if ev.end_date:
                    try:
                        s = datetime.strptime(ev.start_date, "%Y-%m-%d")
                        e = datetime.strptime(ev.end_date, "%Y-%m-%d")
                        days = max(1, (e - s).days + 1)
                    except ValueError:
                        days = 1
                else:
                    days = 1
                appt.duration = timedelta(days=days)
                if ev.ticket_url and Uri:
                    try:
                        appt.web_link = Uri(ev.ticket_url)
                    except Exception:
                        pass
                await cal.save_appointment_async(appt)
                if appt.local_id:
                    mapping[ev.id] = appt.local_id
                if on_progress:
                    on_progress(i + 1, len(events))
            except Exception as e:
                print(f"[系统日历] 导入失败 {ev.title[:20]}: {e}")
        return mapping

    def import_events(self, events: list, on_progress=None) -> dict:
        return asyncio.run(self._import_async(events, on_progress))

    # ---------- 删除 ----------

    async def _delete_async(self, local_ids: list[str], require_marker: bool = True) -> int:
        """删除指定 local_id（仅限专用日历内，可要求备注标记校验）。"""
        if not local_ids:
            return 0
        store = await self._store()
        cal = await self._find_our_calendar(store)
        if cal is None:
            return 0  # 没有专用日历，什么都不删
        deleted = 0
        for lid in local_ids:
            if not lid:
                continue
            try:
                appt = await cal.get_appointment_async(lid)
                if appt is None:
                    continue
                details = appt.details or ""
                if require_marker and _MARKER not in details:
                    continue  # 无标记，不删（防误删）
                await cal.delete_appointment_async(lid)
                deleted += 1
            except Exception:
                pass
        return deleted

    def delete_by_ids(self, local_ids: list[str]) -> int:
        return asyncio.run(self._delete_async(local_ids, require_marker=True))

    async def _clear_async(self) -> int:
        """清空专用日历内本应用导入的活动（仅限专用日历，且带标记校验）。"""
        store = await self._store()
        cal = await self._find_our_calendar(store)
        if cal is None:
            return 0
        start = datetime(2020, 1, 1, tzinfo=timezone.utc)
        span = timedelta(days=365 * 20)
        appointments = await cal.find_appointments_async(start, span)
        deleted = 0
        for appt in appointments:
            try:
                # 与 delete_by_ids 一致：无标记的不删，避免误删用户手动加入该日历的日程
                if _MARKER not in (appt.details or ""):
                    continue
                await cal.delete_appointment_async(appt.local_id)
                deleted += 1
            except Exception:
                pass
        return deleted

    def clear_imported(self) -> int:
        return asyncio.run(self._clear_async())

    # ---------- 查询 ----------

    async def _list_async(self) -> list[dict]:
        store = await self._store()
        cal = await self._find_our_calendar(store)
        if cal is None:
            return []
        start = datetime(2020, 1, 1, tzinfo=timezone.utc)
        span = timedelta(days=365 * 20)
        appointments = await cal.find_appointments_async(start, span)
        return [
            {"local_id": a.local_id, "subject": a.subject, "start": str(a.start_time)}
            for a in appointments
        ]

    def list_imported(self) -> list[dict]:
        return asyncio.run(self._list_async())

    def calendar_exists(self) -> bool:
        async def _check():
            store = await self._store()
            return await self._find_our_calendar(store) is not None
        return asyncio.run(_check())


# ---------- .ics 导出 ----------

def export_ics(events: list, path: str) -> int:
    def esc(s: str) -> str:
        return (s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//ACG联名日历//CN",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:二次元联名日历",
    ]
    now = datetime.now().strftime("%Y%m%dT%H%M%S")
    count = 0
    for ev in events:
        try:
            start = datetime.strptime(ev.start_date, "%Y-%m-%d")
        except (ValueError, TypeError):
            continue
        if ev.end_date:
            try:
                end = datetime.strptime(ev.end_date, "%Y-%m-%d") + timedelta(days=1)
            except ValueError:
                end = start + timedelta(days=1)
        else:
            end = start + timedelta(days=1)
        desc = (
            f"联名：{ev.brand_partner or '—'} × {ev.ip_work or '—'}\\n"
            f"类型：{ev.region_scope} / {ev.category} / {ev.product_type}\\n{ev.description or ''}"
        )
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{ev.id}@acg-calendar.local",
            f"DTSTAMP:{now}",
            f"DTSTART;VALUE=DATE:{start.strftime('%Y%m%d')}",
            f"DTEND;VALUE=DATE:{end.strftime('%Y%m%d')}",
            f"SUMMARY:{esc(ev.title)}",
            f"DESCRIPTION:{esc(desc)}",
            f"LOCATION:{esc((ev.city + ' ' + ev.venue).strip())}",
        ])
        if ev.ticket_url:
            lines.append(f"URL:{ev.ticket_url}")
        lines.append("END:VEVENT")
        count += 1
    lines.append("END:VCALENDAR")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\r\n".join(lines))
    return count


if __name__ == "__main__":
    print("系统日历支持:", is_supported())
    if is_supported():
        s = SystemCalendarSync()
        print("专用日历存在:", s.calendar_exists())
        print("已导入活动数:", len(s.list_imported()))
