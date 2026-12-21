"""品牌联名分类器：从活动标题/描述中自动识别联名品牌、IP、产品类型与地域范围。

词典可扩充；采用关键词命中 + 优先级策略，规则透明、可解释。
"""
from __future__ import annotations

from dataclasses import dataclass

from models import (
    ACTIVITY_TYPES,
    PRODUCT_TYPES,
    REGION_SCOPES,
    Event,
)
from utils import extract_city

# ---- 联名品牌词典（消费/餐饮/零售品牌）----
BRAND_DICT: dict[str, list[str]] = {
    "瑞幸咖啡": ["瑞幸", "luckin", "小蓝杯"],
    "星巴克": ["星巴克", "starbucks"],
    "麦当劳": ["麦当劳", "mcdonald", "金拱门"],
    "肯德基": ["肯德基", "kfc", "kfc"],
    "蜜雪冰城": ["蜜雪冰城", "蜜雪"],
    "喜茶": ["喜茶", "heytea"],
    "奈雪的茶": ["奈雪"],
    "茶百道": ["茶百道"],
    "古茗": ["古茗"],
    "霸王茶姬": ["霸王茶姬", "chagee"],
    "库迪咖啡": ["库迪"],
    "海底捞": ["海底捞"],
    "必胜客": ["必胜客", "pizza hut"],
    "德克士": ["德克士"],
    "华莱士": ["华莱士"],
    "塔斯汀": ["塔斯汀"],
    "名创优品": ["名创优品", "miniso"],
    "优衣库": ["优衣库", "uniqlo", "ut系列", "优衣库ut"],
    "三福": ["三福"],
    "屈臣氏": ["屈臣氏"],
    "罗森": ["罗森", "lawson"],
    "全家": ["全家便利店", "family mart"],
    "711": ["7-11", "711便利店", "7eleven"],
    "泡泡玛特": ["泡泡玛特", "popmart", "pop mart"],
    "卡游": ["卡游"],
    "得力": ["得力"],
    "晨光": ["晨光文具"],
    "网易严选": ["网易严选"],
    "京东": ["京东联动"],
    "淘宝": ["淘宝联动"],
    "支付宝": ["支付宝"],
    "微信": ["微信联动"],
    "高德地图": ["高德地图"],
    "美团": ["美团"],
    "饿了么": ["饿了么"],
    "keep": ["keep联动"],
    "安踏": ["安踏"],
    "李宁": ["李宁"],
    "鸿星尔克": ["鸿星尔克"],
    "特步": ["特步"],
    "完美日记": ["完美日记"],
    "花西子": ["花西子"],
    "珀莱雅": ["珀莱雅"],
    "立白": ["立白"],
    "六神": ["六神"],
    "娃哈哈": ["娃哈哈"],
    "农夫山泉": ["农夫山泉"],
    "元气森林": ["元气森林"],
    "康师傅": ["康师傅"],
    "统一": ["统一方便面"],
    "好想来": ["好想来"],
    "零食很忙": ["零食很忙"],
}

# ---- 二次元 IP 词典 ----
IP_DICT: dict[str, list[str]] = {
    "原神": ["原神", "genshin", "崩坏", "星穹铁道", "绝区零"],
    "王者荣耀": ["王者荣耀", "王者"],
    "和平精英": ["和平精英"],
    "英雄联盟": ["英雄联盟", "lol"],
    "明日方舟": ["明日方舟", "舟游", "方舟"],
    "碧蓝航线": ["碧蓝航线"],
    "少女前线": ["少女前线"],
    "阴阳师": ["阴阳师"],
    "第五人格": ["第五人格"],
    "光与夜之恋": ["光与夜之恋"],
    "恋与制作人": ["恋与制作人"],
    "未定事件簿": ["未定事件簿"],
    "世界之外": ["世界之外"],
    "初音未来": ["初音未来", "初音", "miku", "hatsune"],
    "鬼灭之刃": ["鬼灭之刃", "鬼灭"],
    "进击的巨人": ["进击的巨人", "巨人"],
    "咒术回战": ["咒术回战", "咒术"],
    "海贼王": ["海贼王", "one piece", "航海王"],
    "火影忍者": ["火影忍者", "火影", "naruto"],
    "名侦探柯南": ["柯南", "名侦探柯南"],
    "哆啦A梦": ["哆啦a梦", "机器猫", "doraemon"],
    "蜡笔小新": ["蜡笔小新", "小新"],
    "樱桃小丸子": ["樱桃小丸子", "小丸子"],
    "新世纪福音战士": ["eva", "福音战士", "新世纪福音战士"],
    "高达": ["高达", "gundam"],
    "宝可梦": ["宝可梦", "口袋妖怪", "pokemon", "皮卡丘"],
    "精灵宝可梦": ["精灵宝可梦"],
    "漫威": ["漫威", "marvel", "复仇者", "蜘蛛侠", "钢铁侠"],
    "迪士尼": ["迪士尼", "disney", "玲娜贝儿", "星黛露", "达菲"],
    "三丽鸥": ["三丽鸥", "sanrio", "hello kitty", "凯蒂猫", "库洛米", "玉桂狗", "美乐蒂"],
    "吉伊卡哇": ["吉伊卡哇", "chiikawa", "吉伊", "小八", "乌萨奇"],
    "排球少年": ["排球少年", "haikyuu"],
    "蓝色监狱": ["蓝色监狱", "蓝锁", "bluelock"],
    "我的英雄学院": ["我的英雄学院", "mha"],
    "间谍过家家": ["间谍过家家", "spy family", "阿尼亚"],
    "葬送的芙莉莲": ["芙莉莲", "葬送的芙莉莲"],
    "文豪野犬": ["文豪野犬"],
    "鬼灯的冷彻": ["鬼灯的冷彻"],
    "齐木楠雄": ["齐木楠雄"],
    "家庭教师": ["家庭教师", "reborn"],
    "魔法少女小圆": ["魔法少女小圆", "小圆"],
    "东方Project": ["东方project", "东方project", "东方", "touhou"],
    "女神异闻录": ["女神异闻录", "persona", "p5"],
    "逆转裁判": ["逆转裁判"],
    "银魂": ["银魂"],
    "死神": ["死神", "bleach"],
    "月刊少女野崎君": ["野崎君"],
    "辉夜大小姐": ["辉夜大小姐"],
    "辉夜姬": ["辉夜姬"],
    "孤独摇滚": ["孤独摇滚", "bocchi"],
    "BanG Dream": ["bang dream", "mydream", "mygo", "ave mujica", "roselia"],
    "LoveLive": ["lovelive", "love live", "缪斯", "aqours", "虹咲"],
    "偶像大师": ["偶像大师", "idolmaster", "学园偶像大师"],
    "赛马娘": ["赛马娘", "闪耀优俊少女", "优俊少女"],
    "少女前线2": ["少女前线2"],
    "胜利女神": ["胜利女神", "nikke", "妮姬"],
    "蔚蓝档案": ["蔚蓝档案", "碧蓝档案", "blue archive"],
    "无职转生": ["无职转生"],
    "Re:从零": ["re:从零", "从零开始的异世界"],
    "约战": ["约会大作战", "约战"],
    "刀剑乱舞": ["刀剑乱舞"],
    "偶像梦幻祭": ["偶像梦幻祭", "es", "合奏明星"],
    "光与夜": ["光与夜"],
    "恋与深空": ["恋与深空"],
    "代号鸢": ["代号鸢", "如鸢"],
    "时光代理人": ["时光代理人"],
    "罗小黑": ["罗小黑"],
    "天官赐福": ["天官赐福"],
    "魔道祖师": ["魔道祖师"],
    "狐妖小红娘": ["狐妖小红娘"],
    "一人之下": ["一人之下"],
    "非人哉": ["非人哉"],
    "伍六七": ["伍六七", "刺客伍六七"],
    "灵能百分百": ["灵能百分百", "路人超能100", "mob psycho"],
    "跃动青春": ["跃动青春"],
    "苏丹的游戏": ["苏丹的游戏"],
    "老头环": ["艾尔登法环", "老头环"],
    "塞尔达": ["塞尔达", "zelda"],
    "超级马力欧": ["马力欧", "马里奥", "mario"],
    "任天堂": ["任天堂", "nintendo"],
    "龙珠": ["龙珠", "dragon ball", "七龙珠"],
    "城市猎人": ["城市猎人"],
    "猫和老鼠": ["猫和老鼠", "tom and jerry"],
    "加菲猫": ["加菲猫"],
    "史努比": ["史努比", "snoopy", "花生漫画"],
    "line friends": ["line friends", "布朗熊", "可妮兔"],
    "吾皇万睡": ["吾皇万睡", "吾皇"],
}

# ---- 产品类型关键词（优先级从高到低）----
PRODUCT_RULES: list[tuple[str, list[str]]] = [
    ("游戏内", ["游戏内", "限定皮肤", "皮肤", "卡池", "游戏联动", "版本更新", "联动活动", "礼包", "道具"]),
    ("餐饮", ["咖啡", "奶茶", "茶饮", "餐厅", "餐饮", "甜品", "蛋糕", "冰淇淋", "面包", "套餐", "汉堡", "炸鸡", "火锅", "拉面", "寿司", "便当", "食品", "饮料", "谷子咖啡", "水吧"]),
    ("服饰", ["服饰", "服装", "t恤", "卫衣", "外套", "联名鞋", "球鞋", "帽子", "背包", "ut系列", "优衣库ut"]),
    ("主题店", ["主题店", "主题咖啡", "主题餐厅", "animate cafe", "cafe", "咖啡厅", "女仆", "体验店", "旗舰店"]),
    ("周边", ["周边", "谷子", "手办", "徽章", "吧唧", "立牌", "亚克力", "挂件", "毛绒", "公仔", "海报", "明信片", "贴纸", "卡片", "色纸", "流沙", "摆件", "扭蛋", "盲盒", "通行证"]),
    ("生活方式", ["文具", "家居", "日用品", "洗护", "美妆", "护肤", "香水", "数码", "充电宝", "行李箱"]),
]

# ---- 活动类型关键词 ----
ACTIVITY_RULES: list[tuple[str, list[str]]] = [
    ("游戏联动", ["游戏内", "限定皮肤", "卡池", "版本更新", "手游联动", "游戏联动"]),
    ("快闪店", ["快闪", "pop up", "popup", "限时店", "限定店"]),
    ("主题店", ["主题店", "主题咖啡", "主题餐厅", "animate cafe", "cafe", "咖啡厅", "女仆"]),
    ("品牌联名", ["联名", "联动", "合作", "co-brand", "×", "x "]),
    ("展览", ["展览", "原画展", "纪念展", "特展", "艺术展", "展"]),
    ("漫展", ["漫展", "同人", "comicup", "cp展", "only", "嘉年华", "动漫节"]),
    ("演出", ["演唱会", "live", "音乐会", "演出", "见面会", "舞台剧"]),
    ("周边发售", ["周边", "谷子", "手办", "发售", "预售", "抽选"]),
]

# ---- 国外线上关键词 ----
OVERSEAS_ONLINE_HINTS = [
    "海外", "日本", "国际服", "global", "steam", "官网", "线上发售", "网络限定",
    "线上活动", "epic", "nintendo eshop", "app store", "google play", "亚马逊", "amazon",
]
OVERSEAS_CITY_HINTS = ["东京", "大阪", "京都", "涩谷", "池袋", "秋叶原", "横滨", "名古屋", "福冈"]


@dataclass
class ClassificationResult:
    brand_partner: str = ""
    ip_work: str = ""
    product_type: str = "其他"
    category: str = "其他"
    region_scope: str = "其他"
    matched_brands: list[str] = None  # type: ignore
    matched_ips: list[str] = None  # type: ignore

    def __post_init__(self):
        if self.matched_brands is None:
            self.matched_brands = []
        if self.matched_ips is None:
            self.matched_ips = []


def _match_dict(text: str, dictionary: dict[str, list[str]]) -> list[str]:
    """返回按词典顺序命中的名称列表。"""
    low = text.lower()
    hits: list[str] = []
    for name, keywords in dictionary.items():
        if any(kw.lower() in low for kw in keywords):
            hits.append(name)
    return hits


def classify(title: str, description: str = "", city: str = "", source_name: str = "") -> ClassificationResult:
    """对一条活动做联名标签分类。"""
    text = f"{title} {description}"
    result = ClassificationResult()

    # 品牌与 IP
    brands = _match_dict(text, BRAND_DICT)
    ips = _match_dict(text, IP_DICT)
    result.matched_brands = brands
    result.matched_ips = ips
    result.brand_partner = "、".join(brands[:3])
    result.ip_work = "、".join(ips[:3])

    # 产品类型
    low = text.lower()
    for ptype, keywords in PRODUCT_RULES:
        if any(kw in low for kw in keywords):
            result.product_type = ptype
            break

    # 活动类型
    for atype, keywords in ACTIVITY_RULES:
        if any(kw in low for kw in keywords):
            result.category = atype
            break

    # 地域范围
    city_hit = city or extract_city(title)
    is_overseas_city = any(kw in text for kw in OVERSEAS_CITY_HINTS) or any(
        kw in city_hit for kw in OVERSEAS_CITY_HINTS
    )
    has_online_hint = any(kw in text for kw in OVERSEAS_ONLINE_HINTS)
    if is_overseas_city or has_online_hint:
        # 国外城市或海外平台/线上发售 → 国外线上
        result.region_scope = "国外线上"
    elif "游戏内" in text or "线上活动" in text or "官网" in text:
        result.region_scope = "国内线上"
    elif city_hit:
        result.region_scope = "国内线下"
    else:
        result.region_scope = "其他"

    return result


def apply_classification(event: Event) -> Event:
    """将分类结果写回事件（只填补空字段，不覆盖已有值）。"""
    res = classify(event.title, event.description, event.city, event.source_name)
    if not event.brand_partner:
        event.brand_partner = res.brand_partner
    if not event.ip_work:
        event.ip_work = res.ip_work
    if event.product_type in ("", "其他"):
        event.product_type = res.product_type
    if event.category in ("", "其他"):
        event.category = res.category
    if event.region_scope in ("", "其他"):
        event.region_scope = res.region_scope
    return event


def is_collab_relevant(event: Event) -> bool:
    """判断是否为品牌联名相关活动（用于过滤噪音）。

    命中以下任一条件即认为相关：
    - 有联名品牌 + 有 IP
    - 标题含「联名/联动/×」
    - 活动类型属于品牌联名/游戏联动/主题店/快闪
    """
    if event.brand_partner and event.ip_work:
        return True
    low = event.title.lower()
    if any(kw in low for kw in ("联名", "联动", "×", "co-brand")):
        return True
    if event.category in ("品牌联名", "游戏联动", "主题店", "快闪店"):
        return True
    return False
