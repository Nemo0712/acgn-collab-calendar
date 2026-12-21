"""数据聚合器：统一调度各数据源、去重、写入存储。"""
from __future__ import annotations

import sys
from pathlib import Path

from rapidfuzz import fuzz

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from classifier import apply_classification  # noqa: E402
from models import Event, merge_event  # noqa: E402
from storage import EventStore  # noqa: E402

try:
    from . import bilibili, seed  # 包内导入（PyInstaller 打包后走这条）
except ImportError:  # 直接以脚本运行时
    import bilibili  # type: ignore[no-redef]  # noqa: E402
    import seed  # type: ignore[no-redef]  # noqa: E402


def _normalize_title(title: str) -> str:
    """规范化标题用于相似度比较。"""
    import re
    t = title.lower()
    t = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", t)
    return t


def dedupe_events(events: list[Event]) -> list[Event]:
    """按标题+日期去重，合并相似事件。"""
    result: list[Event] = []
    for ev in events:
        dup = None
        for existing in result:
            if ev.start_date and existing.start_date and ev.start_date != existing.start_date:
                continue
            n1, n2 = _normalize_title(ev.title), _normalize_title(existing.title)
            if not n1 or not n2:
                continue
            ratio = fuzz.ratio(n1, n2)
            # 完全相同或高度相似（含城市前缀差异）
            if ratio >= 88 or n1 in n2 or n2 in n1:
                dup = existing
                break
        if dup:
            merge_event(dup, ev)
        else:
            result.append(ev)
    return result


def collect_all(
    use_bilibili: bool = True,
    use_seed: bool = True,
    bilibili_pages: int = 2,
    bilibili_enrich: int = 6,
) -> list[Event]:
    """从所有数据源采集活动。"""
    all_events: list[Event] = []

    if use_bilibili:
        try:
            print("[采集] B站会员购...", file=sys.stderr)
            bili_events = bilibili.scrape_bilibili_sync(
                pages=bilibili_pages, enrich=bilibili_enrich, only_collab=True
            )
            print(f"[采集] B站会员购: {len(bili_events)} 条", file=sys.stderr)
            all_events.extend(bili_events)
        except Exception as e:
            print(f"[采集] B站会员购失败: {e}", file=sys.stderr)

    if use_seed:
        try:
            seed_events = seed.load_seed_events()
            print(f"[采集] 公开资讯种子: {len(seed_events)} 条", file=sys.stderr)
            all_events.extend(seed_events)
        except Exception as e:
            print(f"[采集] 种子数据失败: {e}", file=sys.stderr)

    # 兜底分类
    for ev in all_events:
        apply_classification(ev)

    return dedupe_events(all_events)


def refresh_store(store: EventStore, **kwargs) -> dict:
    """刷新存储：采集数据并写入，保留用户的收藏/提醒设置。"""
    events = collect_all(**kwargs)

    with store._transaction() as conn:
        # 记录已有事件的用户数据
        existing_user_data: dict[str, dict] = {}
        for row in conn.execute(
            "SELECT id, favorite, in_calendar, reminder_minutes, reminded, note, system_cal_id "
            "FROM events"
        ):
            existing_user_data[row["id"]] = dict(row)

        # 清除未收藏的旧数据
        conn.execute("DELETE FROM events WHERE favorite=0")

        added = 0
        for ev in events:
            ud = existing_user_data.get(ev.id)
            if ud:
                ev.favorite = bool(ud["favorite"])
                ev.in_calendar = bool(ud["in_calendar"])
                ev.reminder_minutes = ud["reminder_minutes"]
                ev.reminded = bool(ud["reminded"])
                ev.note = ud["note"] or ""
                # 关键：保留系统日历导入标记，否则刷新后「取消导入」会失效
                ev.system_cal_id = ud["system_cal_id"] or ""

            data = ev.to_dict()
            data["favorite"] = int(data["favorite"])
            data["in_calendar"] = int(data["in_calendar"])
            data["reminded"] = int(data["reminded"])
            cols = ",".join(data.keys())
            ph = ",".join("?" for _ in data)
            updates = ",".join(f"{k}=excluded.{k}" for k in data if k != "id")
            conn.execute(
                f"INSERT INTO events ({cols}) VALUES ({ph}) ON CONFLICT(id) DO UPDATE SET {updates}",
                tuple(data.values()),
            )
            added += 1

    return {
        "collected": len(events),
        "written": added,
        "total": store.count(),
        "favorites": store.count_favorites(),
    }


if __name__ == "__main__":
    store = EventStore()
    if store.count() == 0:
        print("首次运行，加载种子数据...")
        for e in seed.load_seed_events():
            store.upsert(e)
    result = refresh_store(store, use_bilibili=True, bilibili_pages=2, bilibili_enrich=5)
    print("刷新结果:", result)
