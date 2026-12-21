# 二次元联名日历

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Release](https://img.shields.io/github/v/release/Nemo0712/acgn-collab-calendar)](https://github.com/Nemo0712/acgn-collab-calendar/releases)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)](https://www.python.org/)

一个用 Python 做的桌面应用，自动搜集二次元品牌联名活动，支持多维筛选、加入日历和提醒。界面采用 **MIUI9 风格**（扁平、克制、纯色标题栏 + 细分割线 + MIUI 橙强调色），支持 **浅色 / 深色双主题**。

![浅色主题 · 活动资讯](assets/screenshots/light_events.png)
![深色主题 · 自选日历](assets/screenshots/dark_my_calendar.png)

## ✨ 功能

采用 **A/B/C 三板块**结构，左侧导航切换：

- **A 活动资讯**：浏览所有联名活动，多维筛选（地域/活动类型/产品类型/IP/品牌/城市/关键词），点 ☆ 加入自选
- **B 活动日历**：全部活动的时间轴，月历标记起止日，点某天查看当日活动
- **C 自选日历**：我收藏的活动，月历 + 收藏列表，只对这里的活动提醒

核心能力：

- **自动搜集**：从 B站会员购抓取国内线下联名活动，内置国内线上/国外线上联名资讯种子数据
- **智能分类**：自动识别联名品牌、联名 IP、产品类型、地域范围
- **收藏联动**：在 A/B 板块收藏的活动自动进入 C 板块
- **灵活提醒**：对 C 板块活动设置提醒（提前1小时~7天），Windows 桌面通知 + 应用内提醒中心
- **系统日历同步**：一键把 C 板块收藏活动导入 Windows 日历，支持取消导入；三重防护确保绝不误删原有日程
- **.ics 导出**：导出标准日历文件，可导入任意日历应用（手机/Outlook/Google）
- **双主题**：MIUI9 风格浅色 / 深色模式，一键切换并自动记住选择
- **主题色可选**：8 种预设主题色 + 自定义颜色（HSV 拾色板 / 色相滑块 / RGB / HEX），全界面强调色实时联动
- **系统托盘**：关闭窗口最小化到托盘，后台持续提醒

## 📥 下载安装包

Windows 用户可直接从 [Releases](https://github.com/Nemo0712/acgn-collab-calendar/releases/latest) 下载 `ACGN-Collab-Calendar-v1.0.0-Setup.exe`，双击安装即可（当前用户安装，无需管理员权限）。

## 🚀 启动

### 方式一：双击启动
双击项目根目录的 `启动日历.bat`。脚本会自动选用安装了依赖的 Python；若换了电脑或环境，请先执行 `python -m pip install -r requirements.txt`。

### 方式二：命令行启动
```bash
cd ACGNcollaboration_calendar
python app/main.py
```

首次启动会自动加载种子数据，并在后台自动更新 B站活动。

## 📖 使用说明

1. **更新活动**：点右上角「更新活动」，从数据源重新抓取并合并
2. **A 板块 · 发现**：在左侧筛选面板选择地域/类型/IP/品牌，或直接搜索；点活动卡片右侧 ☆ 收藏
3. **B 板块 · 规划**：查看全部活动的月历，点某天看当天活动；也可在这里收藏
4. **C 板块 · 我的**：查看已收藏活动的月历和列表，双击活动设置提醒时间与备注
5. **设置提醒**：双击任意活动卡片 → 选提醒时间（提前1小时~7天）→ 保存。只有 C 板块（已收藏）的活动会提醒
6. **查看提醒**：C 板块右侧「提醒中心」显示历史提醒；点「测试提醒」验证桌面通知
7. **导入系统日历**：C 板块顶部点「导入到系统日历」，首次会先说明 Windows 日历权限范围，确认后收藏活动写入专用日历「二次元联名日历」
8. **取消导入**：点「取消导入」，只删除本应用导入的活动，**原有日历/日程/提醒完全不受影响**
9. **导出 .ics**：点「导出 .ics」，生成标准日历文件可导入手机或其他日历应用；若活动含你填写的备注，导出前会提示，分享文件时请注意隐私
10. **切换主题**：点右上角「深色 / 浅色」按钮（或托盘菜单）一键切换，选择会被记住
11. **更换主题色**：点右上角「主题色」按钮（或托盘菜单「选择主题色」）→ 选预设色块，或用拾色板 / 色相条 / RGB / HEX 自定义 → 完成。全界面强调色（按钮、星标、日历标记、地域标签等）会统一变化

## 🏗️ 项目结构

```
ACGNcollaboration_calendar/
├── app/
│   ├── main.py                 # 应用入口
│   ├── models.py               # 数据模型 + 筛选维度常量
│   ├── classifier.py           # 品牌联名分类器（词典驱动）
│   ├── utils.py                # 内置工具函数（替代 git 依赖）
│   ├── storage.py              # SQLite 存储
│   ├── calendar_sync.py        # 系统日历导入/取消导入/ics导出
│   ├── scrapers/
│   │   ├── bilibili.py         # B站会员购爬虫
│   │   ├── seed.py             # 国内线上/国外线上种子数据
│   │   └── aggregate.py        # 数据聚合 + 去重
│   ├── gui/
│   │   ├── main_window.py      # 主窗口（A/B/C 三板块）
│   │   ├── color_picker.py     # 自定义主题色选择器（HSV/RGB/HEX）
│   │   ├── nav_sidebar.py      # 左侧板块导航
│   │   ├── calendar_widget.py  # 月历视图
│   │   ├── filter_panel.py     # 筛选面板
│   │   ├── event_list.py       # 活动列表
│   │   ├── detail_dialog.py    # 详情/编辑
│   │   └── theme.py            # MIUI9 双主题（调色板 + QSS 生成 + 持久化）
│   └── reminder/
│       └── notifier.py         # 提醒引擎
├── data/
│   └── calendar.db             # SQLite 数据库（自动生成）
├── 启动日历.bat                # 启动脚本
└── requirements.txt            # 依赖清单
```

## 🛡️ 系统日历导入的安全机制

"取消导入"绝不会误删你原有的日程，有三重防护：

1. **独立专用日历**：所有导入的活动写入单独的「二次元联名日历」，你的原有日历（如「日历」）从不被写入。
2. **名称精确匹配**：删除时严格按日历名称锁定专用日历，名称不匹配就直接放弃，绝不选中其他日历。
3. **备注标记校验**：删除每个活动前检查备注里的 `[ACG联名日历]` 标记，没有标记的不删。

另外，"取消导入"弹窗默认选中「否」，防止误操作。已实测：导入→清空专用日历后，原有日历中的日程完好无损。

## ⚖️ 合规与版权

- **数据来源于公开页面**：活动信息来自 B站会员购公开页面及公开联名资讯，仅作个人查阅与提醒使用。应用以单一固定 UA、低频请求访问，不绕过登录或反爬机制，请遵守平台服务条款；如需商业使用，请先取得数据权利人的授权。
- **版权归原权利人**：活动标题、简介、票价、封面等内容归原权利人所有。本应用不下载或内置封面图片，仅展示文字信息；品牌名与 IP 名称仅用于指示性说明，不代表任何授权、合作或背书关系。
- **开源许可**：本项目基于 anime-con-radar（MIT）改造，完整版权声明、依赖许可证清单见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)。打包分发时请一并保留该文件。
- **隐私**：无账号、无登录、无数据上传、无埋点；收藏、备注、提醒设置均保存在本机 `data/calendar.db`。导入系统日历时会向 Windows 申请日历访问权限，应用仅写入名为「二次元联名日历」的独立日历，详情见上方安全机制。
- **免责声明**：活动日期与票价可能变动，请以主办方/平台官方信息为准。本软件按「现状」提供，不作任何明示或默示担保。

## 🎨 主题系统

界面为 MIUI9 风格：纯色标题栏、1px 细分割线、4px 小圆角、紧凑字号、MIUI 橙（`#FF6900`）强调色，无渐变与 emoji 堆砌。

- **浅色 / 深色双主题**：右上角按钮或托盘菜单一键切换，选择通过 QSettings 持久化，下次启动自动沿用
- **8 种预设主题色**：MIUI 橙（默认）/ 极客蓝 / 樱花粉 / 薄荷绿 / 紫罗兰 / 中国红 / 青柠绿 / 石墨灰
- **自定义主题色**：右上角「主题色」按钮打开选择器，含 HSV 拾色板、色相滑块、RGB / HEX 输入和实时预览，类似 Windows「个性化 > 颜色」
- **HSV 派生算法**：所有强调色（悬停、浅底、边框、星标、日历圆点、地域标签）由主题色按 HSV 实时派生，浅色 / 深色各自调整亮度保证可读；地域语义色（线上蓝 / 线下绿）保持稳定
- **颜色集中管理**：中性色定义在 `app/gui/theme.py` 的 `_NEUTRAL_LIGHT` / `_NEUTRAL_DARK`，强调色由 `derive_accent_colors()` 生成，QSS 由模板生成
- **组件零硬编码**：切换主题只替换 QSS，无需重建组件
- 想改预设色：编辑 `theme.py` 的 `ACCENT_PRESETS` 列表即可

## 🔧 数据与扩展

- **数据源**：B站会员购 API（公开，无需登录）+ 内置公开联名资讯
- **去重**：基于标题相似度（rapidfuzz）+ 日期，自动合并重复活动
- **扩展数据源**：在 `app/scrapers/` 下新增适配器，返回 `Event` 列表，在 `aggregate.py` 中注册即可
- **扩充词典**：编辑 `app/classifier.py` 的 `BRAND_DICT` / `IP_DICT` 提升识别率

## 📝 说明

- 基于开源项目 [anime-con-radar](https://github.com/dreamnight16/anime-con-radar)（MIT）改造，复用了其 B站爬虫思路、数据模型与去重设计；版权声明与依赖许可见 `THIRD_PARTY_NOTICES.md`
- 种子数据为公开联名资讯整理的示例，用于展示「国内线上/国外线上」两类活动；实际使用请以「更新活动」抓取的实时数据为准
- 桌面通知依赖 Windows 通知中心（winotify），若不可用会自动降级为应用内提醒

## ⚙️ 依赖

Python 3.11+：
```
pip install -r requirements.txt
```

## 📦 打包成安装包

需要 PyInstaller 与 Inno Setup 6：

```bash
python -m pip install pyinstaller
QT_QPA_PLATFORM=offscreen python packaging/make_icon.py   # 可选：重新生成图标
python -m PyInstaller packaging/build.spec --distpath dist --workpath build --noconfirm
iscc installer.iss
```

`make_icon.py` 生成两套图标：`assets/app.ico`（PNG 压缩，7 种尺寸，供 PyInstaller 嵌入 exe）和 `assets/setup_icon.ico`（传统 BMP/DIB，供 Inno Setup 的 `SetupIconFile`）。若更换 `--distpath`，需同步修改 `installer.iss` 的 `Source:` 行；更换 `--workpath` 可强制重建 EXE、避免复用旧图标缓存。

生成的安装包在 `installer_output/二次元联名日历-v1.0.0-安装包.exe`（当前用户安装，无需管理员权限）。安装包内附带 `THIRD_PARTY_NOTICES.md` 与说明文档。首次运行 Windows 可能提示「未知发布者」，选择「更多信息 → 仍要运行」即可。

## 🤖 开发说明（AI 辅助声明）

本项目是一个 **vibe coding** 实践：全部代码由 AI 编程助手根据自然语言需求生成，作者负责提出需求、选择方案、测试验证与发布维护，并未逐行手写代码。

- 代码按「现状」提供，不附带任何明示或暗示的担保，详见 [LICENSE](LICENSE)
- 未经过专业安全审计，生产或商业使用前请自行审查
- 数据抓取与活动信息仅用于个人学习与信息聚合，版权归原权利人所有

## 📄 许可证

本项目基于 [MIT License](LICENSE) 开源。第三方组件与数据来源声明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
