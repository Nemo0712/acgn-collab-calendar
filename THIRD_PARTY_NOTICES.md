# 第三方组件与许可声明

本应用使用了以下开源项目。分发、打包或再发布本应用时，请一并保留本文件。

## 1. 改造底座：anime-con-radar

本项目基于 [anime-con-radar](https://github.com/dreamnight16/anime-con-radar) 改造，复用了其 B 站爬虫思路、数据模型与去重设计。上游项目采用 MIT 许可证，以下为完整声明：

```
MIT License

Copyright (c) 2026 dreamnight16

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

上游源码副本保留在 `_upstream/` 目录，其原始 `LICENSE` 文件位于 `_upstream/LICENSE`。

## 2. 运行依赖

| 组件 | 许可证 | 说明 |
| --- | --- | --- |
| PySide6 | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only | Qt for Python。以 LGPL 方式打包分发时，须提供可替换该库的方式（例如动态链接并提供源码获取途径）；以 GPL 方式分发时，整个应用须按 GPL 开源。 |
| httpx | BSD-3-Clause | HTTP 客户端 |
| parsel | BSD-3-Clause | HTML/XML 解析 |
| beautifulsoup4 | MIT | HTML 解析 |
| pydantic | MIT | 数据校验 |
| python-dateutil | BSD-3-Clause | 日期解析 |
| rapidfuzz | MIT | 标题相似度去重 |
| winotify | MIT | Windows 桌面通知 |
| winrt-runtime | MIT | WinRT 运行时 |
| winrt-Windows.Foundation | MIT | WinRT 基础类型 |
| winrt-Windows.Foundation.Collections | MIT | WinRT 集合类型 |
| winrt-Windows.ApplicationModel.Appointments | MIT | Windows 系统日历 |

完整许可证条款以各依赖自带的 `LICENSE` 文件为准。可通过 `pip show <包名>` 或 `importlib.metadata.metadata("<包名>")["License"]` 查询。

## 3. 数据说明

- 活动数据来自 B 站会员购公开页面及公开联名资讯，活动标题、简介、票价、封面等内容的著作权归原权利人所有。
- 应用内出现的品牌名、IP 名称仅用于指示性说明活动信息，不构成任何授权、合作或背书关系。
- 本应用不是官方产品，与所列品牌、IP 权利人无隶属关系。
