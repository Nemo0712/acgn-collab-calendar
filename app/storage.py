"""SQLite 存储层：事件 CRUD、收藏、提醒状态、去重。

基于标准库 sqlite3，避免额外 ORM 依赖。
"""
from __future__ import annotations

import os
import sqlite3
import sys
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from models import Event


def _default_db_path() -> Path:
    """开发时放在项目 data/；打包后放到用户目录，避免临时解压目录丢失数据。"""
    if getattr(sys, "frozen", False):
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        return base / "ACGNCalendar" / "data" / "calendar.db"
    return Path(__file__).resolve().parent.parent / "data" / "calendar.db"


DEFAULT_DB_PATH = _default_db_path()


class EventStore:
    """线程安全的事件存储。"""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            self._local.conn = conn
        return conn

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        conn = self._conn()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    def _init_db(self) -> None:
        with self._transaction() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    source_name TEXT DEFAULT '',
                    source_type TEXT DEFAULT 'ticketing',
                    source_id TEXT DEFAULT '',
                    category TEXT DEFAULT '其他',
                    city TEXT DEFAULT '',
                    venue TEXT DEFAULT '',
                    start_date TEXT DEFAULT '',
                    end_date TEXT DEFAULT '',
                    price_range TEXT DEFAULT '',
                    ticket_url TEXT DEFAULT '',
                    image_url TEXT DEFAULT '',
                    status TEXT DEFAULT '预告',
                    confidence REAL DEFAULT 1.0,
                    scraped_at TEXT DEFAULT '',
                    fingerprint TEXT DEFAULT '',
                    description TEXT DEFAULT '',
                    region_scope TEXT DEFAULT '其他',
                    brand_partner TEXT DEFAULT '',
                    ip_work TEXT DEFAULT '',
                    product_type TEXT DEFAULT '其他',
                    favorite INTEGER DEFAULT 0,
                    in_calendar INTEGER DEFAULT 0,
                    reminder_minutes INTEGER DEFAULT 1440,
                    reminded INTEGER DEFAULT 0,
                    note TEXT DEFAULT '',
                    system_cal_id TEXT DEFAULT ''
                )
                """
            )
            # 迁移：旧数据库增加 system_cal_id 列
            cols = {row[1] for row in conn.execute("PRAGMA table_info(events)").fetchall()}
            if "system_cal_id" not in cols:
                conn.execute("ALTER TABLE events ADD COLUMN system_cal_id TEXT DEFAULT ''")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_start_date ON events(start_date)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_favorite ON events(favorite)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_fingerprint ON events(fingerprint)")

    # ---- 基础 CRUD ----

    def upsert(self, event: Event) -> bool:
        """插入或更新事件。返回 True 表示新增，False 表示更新。"""
        data = event.to_dict()
        data["favorite"] = int(data["favorite"])
        data["in_calendar"] = int(data["in_calendar"])
        data["reminded"] = int(data["reminded"])
        cols = ",".join(data.keys())
        placeholders = ",".join("?" for _ in data)
        updates = ",".join(f"{k}=excluded.{k}" for k in data if k != "id")
        with self._transaction() as conn:
            exists = conn.execute("SELECT 1 FROM events WHERE id=?", (event.id,)).fetchone()
            conn.execute(
                f"INSERT INTO events ({cols}) VALUES ({placeholders}) "
                f"ON CONFLICT(id) DO UPDATE SET {updates}",
                tuple(data.values()),
            )
        return not bool(exists)

    def upsert_many(self, events: list[Event]) -> tuple[int, int]:
        """批量插入，返回 (新增数, 更新数)。"""
        added = updated = 0
        for e in events:
            if self.upsert(e):
                added += 1
            else:
                updated += 1
        return added, updated

    def get(self, event_id: str) -> Event | None:
        row = self._conn().execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()
        return self._row_to_event(row) if row else None

    def get_all(self, only_favorites: bool = False) -> list[Event]:
        sql = "SELECT * FROM events"
        if only_favorites:
            sql += " WHERE favorite=1"
        sql += " ORDER BY start_date ASC, id ASC"
        rows = self._conn().execute(sql).fetchall()
        return [self._row_to_event(r) for r in rows]

    def count(self) -> int:
        return int(self._conn().execute("SELECT COUNT(*) FROM events").fetchone()[0])

    def count_favorites(self) -> int:
        return int(self._conn().execute("SELECT COUNT(*) FROM events WHERE favorite=1").fetchone()[0])

    def delete(self, event_id: str) -> None:
        with self._transaction() as conn:
            conn.execute("DELETE FROM events WHERE id=?", (event_id,))

    def clear_all(self) -> None:
        with self._transaction() as conn:
            conn.execute("DELETE FROM events")

    def clear_scraped(self) -> None:
        """只清除抓取的数据（保留收藏事件）。"""
        with self._transaction() as conn:
            conn.execute("DELETE FROM events WHERE favorite=0")

    # ---- 用户数据更新 ----

    def set_favorite(self, event_id: str, favorite: bool) -> None:
        with self._transaction() as conn:
            conn.execute(
                "UPDATE events SET favorite=?, in_calendar=? WHERE id=?",
                (int(favorite), int(favorite), event_id),
            )

    def set_reminder(self, event_id: str, minutes: int) -> None:
        with self._transaction() as conn:
            conn.execute(
                "UPDATE events SET reminder_minutes=?, reminded=0 WHERE id=?",
                (minutes, event_id),
            )

    def mark_reminded(self, event_id: str) -> None:
        with self._transaction() as conn:
            conn.execute("UPDATE events SET reminded=1 WHERE id=?", (event_id,))

    def set_note(self, event_id: str, note: str) -> None:
        with self._transaction() as conn:
            conn.execute("UPDATE events SET note=? WHERE id=?", (note, event_id))

    def get_reminder_candidates(self) -> list[Event]:
        """获取待提醒事件（已收藏 + 未提醒）。"""
        rows = self._conn().execute(
            "SELECT * FROM events WHERE favorite=1 AND reminded=0 ORDER BY start_date ASC"
        ).fetchall()
        return [self._row_to_event(r) for r in rows]

    # ---- 系统日历导入状态 ----

    def set_system_cal_id(self, event_id: str, local_id: str) -> None:
        """记录活动导入系统日历后的 local_id。"""
        with self._transaction() as conn:
            conn.execute(
                "UPDATE events SET system_cal_id=? WHERE id=?",
                (local_id, event_id),
            )

    def clear_system_cal_id(self, event_id: str) -> None:
        """清除活动的系统日历导入标记。"""
        self.set_system_cal_id(event_id, "")

    def get_imported_events(self) -> list[Event]:
        """获取所有已导入系统日历的活动。"""
        rows = self._conn().execute(
            "SELECT * FROM events WHERE system_cal_id != '' ORDER BY start_date ASC"
        ).fetchall()
        return [self._row_to_event(r) for r in rows]

    def get_imported_ids(self) -> dict[str, str]:
        """返回 {event_id: local_id} 映射。"""
        rows = self._conn().execute(
            "SELECT id, system_cal_id FROM events WHERE system_cal_id != ''"
        ).fetchall()
        return {r["id"]: r["system_cal_id"] for r in rows}

    def clear_all_system_cal_ids(self) -> None:
        """清除所有导入标记（用于取消全部导入后）。"""
        with self._transaction() as conn:
            conn.execute("UPDATE events SET system_cal_id=''")

    # ---- 内部 ----

    @staticmethod
    def _row_to_event(row: sqlite3.Row) -> Event:
        d = dict(row)
        for key in ("favorite", "in_calendar", "reminded"):
            d[key] = bool(d.get(key, 0))
        return Event.from_dict(d)
