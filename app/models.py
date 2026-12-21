"""数据模型：在上游 EventRecord 基础上扩展品牌联名标签与用户日历数据。"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from datetime import datetime

from utils import stable_id


# ---- 受支持的筛选维度（GUI 下拉框直接用这些常量）----

REGION_SCOPES = ["国内线下", "国内线上", "国外线上", "其他"]
ACTIVITY_TYPES = ["品牌联名", "快闪店", "主题店", "展览", "漫展", "演出", "游戏联动", "周边发售", "其他"]
PRODUCT_TYPES = ["餐饮", "周边", "服饰", "游戏内", "主题店", "生活方式", "其他"]


@dataclass
class Event:
    """一条联名活动记录。"""

    # 基础字段（复用上游 schema）
    id: str
    title: str
    source_name: str = ""
    source_type: str = "ticketing"
    source_id: str = ""
    category: str = "其他"          # 活动类型
    city: str = ""
    venue: str = ""
    start_date: str = ""
    end_date: str = ""
    price_range: str = ""
    ticket_url: str = ""
    image_url: str = ""
    status: str = "预告"
    confidence: float = 1.0
    scraped_at: str = ""
    fingerprint: str = ""
    description: str = ""

    # 品牌联名扩展标签
    region_scope: str = "其他"      # 地域类型：国内线下/国内线上/国外线上
    brand_partner: str = ""         # 联名品牌方（瑞幸、麦当劳…）
    ip_work: str = ""               # 联名 IP（原神、初音未来…）
    product_type: str = "其他"      # 联名产品类型

    # 用户日历数据
    favorite: bool = False          # 是否收藏/加入日历
    in_calendar: bool = False       # 是否加入我的日历（与 favorite 联动，保留兼容）
    reminder_minutes: int = 1440    # 提前提醒分钟数，默认提前 1 天
    reminded: bool = False          # 是否已提醒过
    note: str = ""                  # 用户备注
    system_cal_id: str = ""         # 导入系统日历后的 local_id（空表示未导入）

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Event":
        valid = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in valid})

    @property
    def is_multi_day(self) -> bool:
        return bool(self.end_date and self.end_date != self.start_date)

    @property
    def date_label(self) -> str:
        if self.end_date and self.end_date != self.start_date:
            return f"{self.start_date} ~ {self.end_date}"
        return self.start_date

    @property
    def tag_summary(self) -> str:
        parts = [p for p in (self.region_scope, self.category, self.product_type) if p and p != "其他"]
        return " · ".join(parts)

    def days_until(self, today: datetime | None = None) -> int:
        """距离开始日的天数（负数表示已开始/过期）。"""
        if not self.start_date:
            return 9999
        try:
            target = datetime.strptime(self.start_date, "%Y-%m-%d")
        except ValueError:
            return 9999
        base = today or datetime.now()
        return (target.date() - base.date()).days


def make_event_id(source_name: str, title: str, start_date: str, source_id: str = "") -> str:
    """生成稳定的事件 ID。"""
    parts = [source_name, title, start_date]
    if source_id:
        parts.append(source_id)
    return f"{source_name}_{stable_id(*parts)}"


def merge_event(base: Event, incoming: Event) -> Event:
    """合并两条重复事件：用非空字段补齐空字段。"""
    result = base
    for f in fields(Event):
        name = f.name
        if name in ("id", "favorite", "in_calendar", "reminder_minutes", "reminded", "note", "system_cal_id"):
            continue
        bval = getattr(base, name)
        ival = getattr(incoming, name)
        if (bval in ("", None, 0, "其他", "预告") or not bval) and ival not in ("", None, 0):
            setattr(result, name, ival)
    return result
