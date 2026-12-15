# 网站与汇报的采集、筛选和构建

原始检索与正文核对集中在 2026 年 12 月 12 日，交接版整理于 12 月 13 日。选定的共同情景、输入和交付标准见[网站任务](../website-development/dataset/任务-W.md)和[汇报任务](../presentation/dataset/任务-S.md)。[人工复核](../docs/网站与汇报-人工复核.md)仅覆盖对话中明确讨论的三项。

| 场景 | 入池线索 | A 已评分 | B 可见部分 | C 仅索引 | 完整入选 | 局部入选 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [网站开发](../website-development/dataset/材料筛选.csv) | 86 | 18 | 7 | 61 | 11 | 2 |
| [汇报 PPT](../presentation/dataset/材料筛选.csv) | 92 | 22 | 8 | 62 | 11 | 3 |

## 如何查回材料

- [网页检索](网页检索.csv)保留计划中的起点和中英文查询词。筛选表里的“采集记录”可按检索组回查。一组内的查询共同用于发现候选，不能据此断言某条只出现于一个查询。
- [扩展请求记录](检索记录.csv)另记 32 次接口或订阅请求，31 次返回成功。状态码只说明请求是否取得结果。Presentation Zen 的订阅地址返回 404，未用于提取。全部结果先按标题和情景相关性选取一部分进入筛选表，没有把接口返回条数加成候选总数。
- 网站、汇报均使用了网页搜索之外的 HN Algolia、Stack Exchange、DEV、Open Library、Crossref、Apple Podcasts 搜索。另访问原生订阅补充作者文章。两组均保留社交社区与视频、论坛、传统媒体及出版线索。网站订阅当时多为单项样式技巧，没有据此入选整站卡片。
- Stack Exchange 先查问题再展开到具体回答，引用时定位到回答 ID。DEV 和订阅索引只用于发现，入选前再读正文。例如 WL2 来自 DEV 的长文，S9 来自 Duarte 订阅中的原文，SL1、SL2 来自 DEV。报纸例子可按 The Guardian 查找，图书和部分出版物只保留题名及位置。
- 传播观察记录论坛得分、反应数、书目版本或引用计数。不同平台不相加，也不用热度代替质量。没有可用数字的保留空白。没有把个人复盘、教学案例或平台的使用说明当成独立的效果验证。
- 方法编号标识本项目的推荐位置。新增两批的材料 ID 取表中原链接 UTF-8 字节的 SHA-1 前八位大写字符。换来源要更新材料 ID。原链接相同的条目在同一批内合并，涉及同一观点或引用关系的材料也不能重复计票。

## 借鉴的开源检索方式

沿用论文批次的采集函数。按 [SearXNG](https://github.com/searxng/searxng) 的分来源请求方式分开处理论坛与一般网页，按 [Paper Search MCP](https://github.com/openags/paper-search-mcp) 的跨库检索思路补查出版元数据，按 [RSSHub](https://github.com/DIYgod/RSSHub) 的站点订阅思路读取现成的原生源。没有把三个项目算作三份独立证据，也没有把课程目录和付费摘要当作已核全文。

## 复用与更新

[方法总索引](../方法总索引.csv)覆盖三个场景。按“范围”区分完整与局部，S7 的编号保留了历史位置。取“任务文件”中“当前选择”之前的正文，再取一份“方法文件”。推荐和主分不必传到生成步骤。若不编程，可直接使用离线阅读页的复制按钮。

项目中的两份新增数据以卡片 Markdown 和筛选 CSV 为准。新增一张时同步修改筛选表、卡片和 `build.py` 的导航顺序，先放完整方法再放局部。Python 3 和 `markdown-it-py` 可运行以下命令。

```sh
python dataset-tools/build.py
python dataset-tools/pack.py
python dataset-tools/pack.py --check
```

第一条校验新增场景的评分、局部上限、来源、材料 ID 和结构，再生成目录和离线 HTML。修改论文卡片时先运行 `python paper-writing/dataset/build.py`。第二条读取三组方法和[协作评审表](../handoff/协作评审.csv)，刷新总索引、[对接数据](../handoff/dataset.json)、五份样例、[方法提炼](../方法提炼.html)、[模拟对话](../继续协作.html)、[协作工具](../协作工具.html)和 `vision-experience-0.5.1.zip`。论文试点还会按 [paper.py](../handoff/paper.py) 把四篇路线正文与[按进度使用的参考](../paper-writing/协作参考.md)编入交接数据。路线来源和阅读顺序在相应 Markdown 与 `PATHS` 中维护，匹配逻辑在 [assist.js](../handoff/assist.js)。最后一条只检查现有交付物与原件是否一致。以上命令不发起搜索。交接包内有[读取示例](../handoff/README.md)，构建脚本留在项目中。

每张 Markdown 卡的“结构”段写原理和带出处的关系，末尾七项写协作要点、交回内容和缺材料时的做法。字段由 [extract.py](../handoff/extract.py) 统一解析，具体写法见[提炼指南](../docs/方法提炼指南.md)。调整后要重新构建。新增方法还需同步协作评审表、`handoff/discover.py` 中的主题和 `handoff/assist.js` 中的选用条件。两张离线页的模板是 `dataset-tools/extract.html.in` 和 `dataset-tools/assist.html.in`，浏览器和命令行共用同一套选法。
