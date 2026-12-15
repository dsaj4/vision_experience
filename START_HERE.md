# VisionTree · 从新情境发现方法

**运行本分支的实时版**　在下方指定工作区执行 `.\.venv\Scripts\python.exe -X utf8 -m visiontree`，打开[本机新对话](http://127.0.0.1:8765/)。[技术与复查说明](docs/实时发现.md)包含联网、空库和离线命令。下文的基线与旧入口行为用于对照。

**本轮完成分工 1 的实时检索和方法提炼。** 目标是让第一次使用的人直接说出自己的处境，系统就能找到值得读的原文，整理出一套能与 AI 一起用的方法。交付日期沿用 2026 年 12 月 22 日的现场演示安排。先完成可运行的版本，无需等到当天。

先读[验收与试用办法](dev/验收.md)，再动手。新会话可以直接复制[启动提示词](dev/启动提示词.txt)。这份说明和开发工具独立于 0.5.1 的离线交付包。

## 进入工作区

本机使用 `feature/context-discovery` 分支，起点为 `247b599`。原来的 `feature/stage-one-chat` 保留演示。用 PowerShell 在新工作区运行以下命令，不需要激活虚拟环境。

```powershell
Set-Location -LiteralPath "$HOME\.codex\worktrees\experience-discovery\vision-experience"
git status --short --branch
.\.venv\Scripts\python.exe dev/check.py
```

- 日常检查默认离线。先查依赖、Node 语法、单元测试、打包和原文，再用无头 Chrome 切换三个场景、发送论文原句。最后回放 [12 条开发输入](dev/cases.json)。程序退出成功只表示基线工具可运行。回放中会看到旧版判断错误，改进这些判断正是本轮任务。
- 只看旧版输出用 `.\.venv\Scripts\python.exe dev/check.py --replay-only`。新入口的测试只传 `context`，旧版的 `legacy_task` 和人工评语 `expectation` 不能进入产品输入、检索词或模型提示词。
- 另外检查网络用 `.\.venv\Scripts\python.exe dev/check.py --probe-public`。只发旧版 P2 预设的公开检索词，不发送开发案例，不调用模型。通道成功仅表示能取回线索。若只有一部分成功，看每个来源的状态。
- 启动时先用 `git status` 确认位置及已有改动。后续在本分支按阶段提交，保留可回退版本，不覆盖原分支。敏感调试记录放在已忽略的 `dev/local/`。最终发布的报告应脱敏，能从干净环境重现。

## 这台电脑已有的工具

| 组件 | 状态与用法 |
| --- | --- |
| Python 3.14.0 | 独立 `.venv`，已装好 [开发依赖](dev/requirements.txt)。使用 `.\.venv\Scripts\python.exe` 能避开系统的 `python.bat`。 |
| Node.js 24.13.1 | 旧匹配器和测试用 Node 内置功能，不需要 npm 安装。 |
| Chrome 和 Playwright | 使用本机 Chrome 的无头模式。离线演示可直接打开[继续协作.html](继续协作.html)。 |
| 本地原文 | `sources/local/originals/` 里有 40 份独立副本，对照[索引](sources/原文索引.csv)核验。该目录不进 Git，也不进入公开包。 |
| 模型 | 准备时进程里有 `DASHSCOPE_API_KEY`、`DASHSCOPE_MODEL`、`DASHSCOPE_TIMEOUT_SECONDS`。仅确认存在，未调用或验证额度。启动后重新检查是否可用，只在服务端读取。请勿打印值、复制到前端、存入代码或提交密钥。 |

如虚拟环境丢失，在该目录执行 `python -m venv .venv` 和 `.\.venv\Scripts\python.exe -m pip install -r dev/requirements.txt`。在其他电脑上需另备 Chrome 和获准使用的原文副本。Git 中的公开副本只覆盖部分材料。不要把漏审的原件当作核验通过。

## 先复现一次，再动匹配器

基线 `247b599` 下，论文原句在浏览器和命令行都被追问是否已有图表、笔记或草稿。继续交给 `discover.py -` 时退出码为 2，尚未发出请求。其余对照见下表。

| 开发输入 | 旧版实际表现 |
| --- | --- |
| paper-start、paper-phrase、paper-review | `needs_context`，泛问写作材料 |
| paper-negative、paper-order | 选 P2，忽略否定词或先后顺序 |
| paper-notes | 选 P11，越过找研究问题的阶段 |
| website-scope、website-consent | W2 → W3，保留权限约束 |
| slides-conflict、slides-partial | S2 先核证，S7 需用户允许局部补充 |
| new-domain、missing-goal | 都要求先选 W、P、S，分不清领域陌生和目标不清 |

## 从哪里改

| 入口 | 当前职责 | 下一步核对 |
| --- | --- | --- |
| [页面模板](dataset-tools/demo.html.in) | `send` 只传当前输入和已选场景给本地规则 | 提供空白新对话，保留真实上下文，示例对话不混入。让真实检索在页面里跑通。 |
| [本地匹配](handoff/assist.js) | `prepare` 先要求 W/P/S，`choose` 按正则选方法 | 已审库可提供候选。未命中、弱命中、缺少前置条件都不能阻断独立检索。 |
| [找线索](handoff/discover.py) | `FOCUS` 和 `reviews` 依赖已有方法编号，`--live` 返回题录、仓库简介和评论 | 从实际任务生成查询，补齐正文获取、证据核验和提炼流程。保留旧 CLI 的兼容路径。 |
| [提取校验](handoff/extract.py) · [写作路线](handoff/paper.py) | 核查原文位置，连接完整路线和按需参考 | 复用已有结构和审核经验，避免将新生成内容误标为已审。 |
| [打包](dataset-tools/pack.py) · [测试](tests/) | 模板和材料生成页面、数据及离线包 | 按需修改源文件并重新生成，避免手改内嵌数据或历史压缩包。新服务说明单独写清启动命令。 |

旧应用没有实时后端。可以加一个只监听本机的服务提供新对话和服务端检索，兼容旧离线入口。不要直接把仓库根目录作为静态服务器目录。特别注意 `.git`、`.env`、原件、日志和模型配置不能被页面读到。

进一步阅读按需选择[方法提炼指南](docs/方法提炼指南.md)、[从原文到写作路线](docs/从原文到写作路线.md)、[协作适用性](docs/协作适用性.md)、[网站与汇报人工复核](docs/网站与汇报-人工复核.md)和[现有接口](handoff/README.md)。[原排期](docs/experience-discovery-plan.md)保留历史讨论，实际验收按本轮约定执行。
