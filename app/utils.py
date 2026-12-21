"""内置工具函数，替代上游依赖 chinese_scraper_utils（网络受限无法安装）。

提供城市提取/规范化、日期解析、类别猜测、稳定 ID 等能力。
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime

# 单一、可识别的 User-Agent：不做 UA 轮换来规避站点识别，便于站点方识别与联系。
USER_AGENT = "ACGCollaborationCalendar/1.0 (personal desktop app; low-frequency read-only access)"

# 中国城市别名 -> 规范名
_CITY_ALIASES = {
    "北京市": "北京", "上海市": "上海", "广州市": "广州", "深圳市": "深圳",
    "杭州市": "杭州", "成都市": "成都", "武汉市": "武汉", "重庆市": "重庆",
    "南京市": "南京", "苏州市": "苏州", "天津市": "天津", "西安市": "西安",
    "长沙市": "长沙", "郑州市": "郑州", "青岛市": "青岛", "厦门市": "厦门",
    "大连市": "大连", "济南市": "济南", "合肥市": "合肥", "福州市": "福州",
    "昆明市": "昆明", "沈阳市": "沈阳", "哈尔滨市": "哈尔滨", "长春市": "长春",
    "石家庄市": "石家庄", "太原市": "太原", "南昌市": "南昌", "贵阳市": "贵阳",
    "南宁市": "南宁", "海口市": "海口", "兰州市": "兰州", "洛阳市": "洛阳",
    "无锡市": "无锡", "宁波市": "宁波", "温州市": "温州", "佛山市": "佛山",
    "东莞市": "东莞", "珠海市": "珠海", "中山市": "中山", "惠州市": "惠州",
}

_CITY_NAMES = [
    "北京", "上海", "广州", "深圳", "杭州", "成都", "武汉", "重庆", "南京",
    "苏州", "天津", "西安", "长沙", "郑州", "青岛", "厦门", "大连", "济南",
    "合肥", "福州", "昆明", "沈阳", "哈尔滨", "长春", "石家庄", "太原",
    "南昌", "贵阳", "南宁", "海口", "兰州", "洛阳", "无锡", "宁波", "温州",
    "佛山", "东莞", "珠海", "中山", "惠州", "香港", "澳门", "台北", " Tokyo",
    "东京", "大阪", "京都", "涩谷", "池袋", "秋叶原", "横滨", "名古屋", "福冈",
]

_CATEGORY_HINTS = [
    (("联名", "联动", "咖啡", "cafe", "café", "茶饮", "餐厅", "主题店"), "品牌联名"),
    (("快闪", "pop up", "popup", "限定店"), "快闪店"),
    (("漫展", "同人", "comicup", "cp展", "only", "嘉年华"), "漫展"),
    (("展览", "原画展", "纪念展", "特展", "艺术展"), "展览"),
    (("演唱会", "live", "音乐会", "演出", "见面会"), "演出"),
    (("游戏", "手游", "皮肤", "卡池", "版本更新"), "游戏联动"),
    (("周边", "谷子", "手办", "徽章", "吧唧", "立牌"), "周边发售"),
]


def stable_id(*parts: object, prefix: str = "") -> str:
    """基于输入生成稳定的短 ID（16 位十六进制）。"""
    raw = "|".join(str(p) for p in parts)
    return prefix + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def normalize_city(city: str) -> str:
    """规范化城市名称，去掉「市」后缀。"""
    if not city:
        return ""
    city = city.strip()
    return _CITY_ALIASES.get(city, city)


def extract_city(text: str) -> str:
    """从文本中提取城市名。"""
    if not text:
        return ""
    for alias, canonical in _CITY_ALIASES.items():
        if alias in text:
            return canonical
    for name in _CITY_NAMES:
        if name.strip() and name in text:
            return name.strip()
    return ""


def parse_date(text: str) -> str:
    """尽力将任意日期文本解析为 YYYY-MM-DD，失败返回空串。"""
    if not text:
        return ""
    text = str(text).strip()
    # 纯数字时间戳
    if text.isdigit() and len(text) in (10, 13):
        try:
            ts = int(text)
            if len(text) == 13:
                ts //= 1000
            return datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
        except (ValueError, OSError, OverflowError):
            pass
    # 常见格式
    patterns = [
        r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})",
        r"(\d{1,2})月(\d{1,2})日",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m:
            g = m.groups()
            if len(g) == 3:
                y, mo, d = int(g[0]), int(g[1]), int(g[2])
            else:
                now = datetime.now()
                mo, d = int(g[0]), int(g[1])
                y = now.year
                # 若月份明显早于当前月，视为明年
                if mo < now.month - 6:
                    y += 1
            try:
                return datetime(y, mo, d).strftime("%Y-%m-%d")
            except ValueError:
                continue
    return ""


def extract_date(text: str) -> str:
    """从文本中提取日期，返回 YYYY-MM-DD。"""
    return parse_date(text)


def guess_category(text: str) -> str:
    """根据文本关键词猜测活动类别。"""
    if not text:
        return "其他"
    low = text.lower()
    for keywords, category in _CATEGORY_HINTS:
        if any(k.lower() in low for k in keywords):
            return category
    return "其他"


def clean_text(text: str, limit: int = 500) -> str:
    """清理文本：压缩空白、截断。"""
    if not text:
        return ""
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def is_valid_iso_date(value: str) -> bool:
    """校验 YYYY-MM-DD 格式。"""
    if not value:
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False
