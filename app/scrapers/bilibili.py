"""B站会员购爬虫：抓取国内线下联名活动（展览/快闪/主题店/演出）。

复用上游 anime-con-radar 的 API 思路，内置化实现。

合规约束：
- 仅访问公开页面接口，不绕过登录、验证码或任何反爬/风控机制；
- 使用单一可识别的 User-Agent，不做 UA 轮换伪装；
- 低频率、限量请求（每页间隔 1.5 秒，默认最多 2 页），仅供个人本地查阅；
- 使用前请遵守平台服务条款；商业用途请先取得数据权利人授权。
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from classifier import apply_classification  # noqa: E402
from models import Event, make_event_id  # noqa: E402
from utils import USER_AGENT, normalize_city, parse_date  # noqa: E402

API_LIST = "https://show.bilibili.com/api/ticket/project/listV2"
API_DETAIL = "https://show.bilibili.com/api/ticket/project/get"

# project_type: 1=展览 2=演出 3=活动 4=其他
PROJECT_TYPES = [1, 3, 4]

# 联名相关关键词，用于从会员购海量活动中筛选联名活动
COLLAB_KEYWORDS = [
    "联名", "联动", " × ", "x ", "主题店", "主题咖啡", "cafe", "咖啡", "快闪",
    "谷子", "周边", "animate", "only", "同人", "嘉年华", "漫展", "谷子店",
]


def _headers() -> dict:
    return {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Referer": "https://show.bilibili.com/",
    }


async def _fetch_list(client: httpx.AsyncClient, project_type: int, pages: int = 2) -> list[dict]:
    """抓取某一类型的项目列表。"""
    items: list[dict] = []
    for page in range(1, pages + 1):
        params = {
            "version": "134", "page": page, "pagesize": 20,
            "project_type": project_type, "platform": "web",
            "area": "0", "p_type": str(project_type),
        }
        try:
            r = await client.get(API_LIST, params=params, timeout=20)
            obj = r.json()
            if obj.get("errno") != 0:
                break
            data = obj.get("data", {}) or {}
            page_items = data.get("result", []) or []
            for it in page_items:
                if not it.get("project_type"):
                    it["project_type"] = project_type
            items.extend(page_items)
            if len(page_items) < 20:
                break
            total = data.get("total", 0) or 0
            if page * 20 >= total or page >= 10:
                break
        except Exception:
            break
        await asyncio.sleep(1.5)  # 低频请求，避免给站点造成负担
    return items


async def _fetch_detail(client: httpx.AsyncClient, pid: int) -> dict:
    """抓取项目详情（补充票价、介绍）。"""
    try:
        r = await client.get(API_DETAIL, params={"version": "134", "id": pid, "platform": "web"}, timeout=15)
        obj = r.json()
        if obj.get("errno") == 0:
            return obj.get("data", {}) or {}
    except Exception:
        pass
    return {}


def _parse_tlabel(tlabel: str) -> tuple[str, str]:
    if not tlabel:
        return "", ""
    tlabel = tlabel.replace(".", "-").strip()
    if " - " in tlabel:
        start, end = tlabel.split(" - ", 1)
        end = end.strip()
        if len(end) < 8:
            end = start[:5] + end
        return start.strip(), end.strip()
    return tlabel, ""


def _extract_price(detail: dict) -> str:
    prices: list[float] = []
    for perf in detail.get("performance", []) or []:
        for screen in perf.get("screenList", []) or []:
            skus = screen.get("skuList", []) or screen.get("skus", []) or []
            for s in skus:
                p = s.get("price", 0)
                if p:
                    prices.append(p)
    if prices:
        lo, hi = min(prices), max(prices)
        if lo and hi:
            return f"¥{int(lo/100)}-{int(hi/100)}" if lo > 100 else f"¥{int(lo)}-{int(hi)}"
    return ""


def _looks_like_collab(title: str) -> bool:
    """判断是否为联名相关活动。"""
    low = title.lower()
    return any(kw.lower() in low for kw in COLLAB_KEYWORDS)


async def scrape_bilibili(pages: int = 2, enrich: int = 6, only_collab: bool = True) -> list[Event]:
    """抓取 B站会员购活动，返回 Event 列表。"""
    results: list[Event] = []
    async with httpx.AsyncClient(headers=_headers(), follow_redirects=True) as client:
        raw_items: list[dict] = []
        for ptype in PROJECT_TYPES:
            batch = await _fetch_list(client, ptype, pages=pages)
            print(f"  [bilibili] type={ptype}: {len(batch)} 条", file=sys.stderr)
            raw_items.extend(batch)
            await asyncio.sleep(1.5)

        # 去重（API 可能重复返回）
        seen: set[int] = set()
        unique: list[dict] = []
        for it in raw_items:
            pid = it.get("id")
            if pid and pid not in seen:
                seen.add(pid)
                unique.append(it)

        # 补充详情
        for it in unique[:enrich]:
            pid = it.get("id")
            if pid:
                it["_detail"] = await _fetch_detail(client, pid)
            await asyncio.sleep(0.5)

        for it in unique:
            detail = it.get("_detail", {}) or {}
            title = detail.get("name") or it.get("project_name") or it.get("name", "")
            if not title:
                continue
            if only_collab and not _looks_like_collab(title):
                continue
            pid = str(it.get("id") or "")
            start, end = _parse_tlabel(it.get("tlabel", ""))
            start = parse_date(start) or start
            end = parse_date(end) or end
            cover = it.get("cover", "")
            if cover and not cover.startswith("http"):
                cover = "https:" + cover
            desc = str(detail.get("introduce", "") or "")
            status_raw = (it.get("countdown", "") + it.get("label", "")).lower()
            status = "售票中" if any(k in status_raw for k in ("热卖", "售票", "销售")) else "预告"

            ev = Event(
                id=make_event_id("bilibili", title, start, pid),
                title=title,
                source_name="bilibili会员购",
                source_type="ticketing",
                source_id=pid,
                city=normalize_city(it.get("city", "")),
                venue=str(it.get("venueId", "")) if not str(it.get("venueId", "")).isdigit() else "",
                start_date=start,
                end_date=end or None,
                price_range=_extract_price(detail) or None,
                ticket_url=f"https://show.bilibili.com/platform/detail.html?id={pid}",
                image_url=cover or None,
                status=status,
                confidence=1.0,
                description=desc[:300],
                category="其他",
            )
            # 场馆 ID 解析（B站返回数字 ID，尝试从详情取场馆名）
            if detail.get("venueName"):
                ev.venue = detail["venueName"]
            apply_classification(ev)
            results.append(ev)
    return results


def scrape_bilibili_sync(pages: int = 2, enrich: int = 6, only_collab: bool = True) -> list[Event]:
    """同步包装，供 GUI 线程调用。"""
    return asyncio.run(scrape_bilibili(pages=pages, enrich=enrich, only_collab=only_collab))


if __name__ == "__main__":
    events = scrape_bilibili_sync(pages=2, enrich=4)
    print(f"\n共抓取 {len(events)} 条联名活动：")
    for e in events[:15]:
        print(f"  [{e.start_date}] {e.title[:40]} | {e.city} | {e.brand_partner}×{e.ip_work}")
