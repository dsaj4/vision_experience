# 接入方法、证据和这一轮协作

## 实测回放和交付预览

0.5.2 的[演示首页](../继续协作.html)展示[实测记录](replays.json)和单独维护的[演示解说](demo-notes.json)。多轮回放可以点旧回复，查看当时的条件与交付。用户自行输入只使用原来的本地匹配器，不会检索回放答案。

「执行步骤」可展开历史阶段、查询与耗时。「交付内容」按本轮生成离线 JSON，`turnId` 关联同一轮的 `method`、`sources`、`evidence` 和 `execution`。分工 2 按需附上 `modeling`，实测方法的应用顺序不代表因果。分工 3 读取 `collaboration` 内的 `instruction`、`firstOutput`、`decision`、`check` 和 `stop`。没有可靠结果时不提供下载。演示包不会自动执行任务或外发。

## 先看匹配结果

双击[模拟对话](../继续协作.html)。[论文写作](../继续协作.html#P)、[网站开发](../继续协作.html#W)、[汇报 PPT](../继续协作.html#S)共提供 25 个模拟情境。对话与 [cases.json](cases.json) 中的情境对应，演示文案见 [conversations.json](conversations.json)。每次匹配复用 `prepare`，根据返回的来源编号选取[原文短摘与译文](excerpts.json)。可复制整理后的方法和原始出处。

页面上的新输入只在本地按当前场景和本条消息匹配，不拼接模拟对话，不调用模型。不确定时先提示补充。历史消息中的“匹配到 1 篇原文”可以调回那一轮的依据。要使用真实材料组装指令，打开右上角菜单中的协作工具。方法库仍为 0.5。

## 用当前对话生成一次交接

解压后打开[协作工具](../协作工具.html#work)。有 AI 初稿时，先看原稿哪些地方要保留。页面给出这一轮的目标、可交给 AI 的工作、留给用户的判断和验收办法。确认后把指令复制回原对话。浏览器只在内存中保存输入，不会读取其他窗口。

从仓库根目录或解压目录执行以下命令可以拿到同样的结果。新入口用 Node.js 20 以上，无需安装第三方包。原来的 Python 读取方式继续可用。

```sh
node handoff/assist.js P "AI 写完了结果段，帮我核对结论有没有超出证据"
node handoff/assist.js W "手机上第二张图太小，只改这一处，保留试用按钮"
node handoff/assist.js S "试点建议已确定，试讲超时两分钟"
node handoff/assist.js P "初稿第三段和第一段重复" --local
```

应用里传入自己的数据。命令行需要带上材料时也可用 `node handoff/assist.js --stdin` 读取同样结构的 UTF-8 JSON。建议通过标准输入传入内部材料，避免写入命令历史。

```js
const { prepare } = require('./handoff/assist.js')
const data = require('./handoff/dataset.json')
const result = prepare(data, {
  task_id: 'P',
  context: '只改这两段草稿里的重复内容，保留引用。',
  material: '第1段　……\n第2段　……',
  include_supplements: true
})
if (result.status === 'ready') console.log(result.method.id, result.prompt)
else console.log(result.question)
```

| 输入 | 使用方式 |
| --- | --- |
| `task_id` | 传 W、P 或 S。任务方向由调用方提供。 |
| `context` | 当前进度、希望改动的位置、已确认的条件。用来匹配工作和识别用户授予的权限。 |
| `material` | 可省略。原话、图表或代码以引用材料传给原对话，不进入检索词。核对论文结论时，如果材料注明图表缺失，改用待核清单。 |
| `method_id` | 可手选同场景的方法。不填则根据进度匹配。 |
| `route_id` | 论文可选 `argument`、`notes`、`figures`、`feedback`。留空按进度匹配。 |
| `diagram` | 省略时仅在进度中明确提出画图才返回方法关系。true 请求，false 关闭。文字中明确说不画时也关闭。 |
| `include_supplements` | 默认为 false。只修局部时可设为 true，仍需满足所选方法的前提。 |

`ready` 表明已组装指令。用 `context`、`material` 和 `method` 接下游，`reason` 解释为何选它，`selection` 区分规则与手选。`prompt` 只用于这一轮。两组都应优先用实际进度，避免把 `data.tasks` 的模拟条件、`first_output` 里的示例数字或 `cases.json` 的参考改稿当成用户材料。

### 论文写作怎样把整篇和局部连起来

[写作路线和归纳方法](../docs/从原文到写作路线.md)说明了取舍。阅读页按 `data.paper.routes` 展示导读、正文、模拟案例和署名依据。每条路线的 `stages` 只列常用的进度，`references` 中还有跨路线的参考。21 项参考对应 13 个来源编号。单篇来源和评分都留在原位。

```js
const r = prepare(data, {
  task_id: 'P',
  route_id: 'argument',
  context: '有图表，还没有初稿，先理清主线。'
})
if (r.status === 'ready') {
  const action = r.reference?.collaboration ?? r.method.collaboration
  const output = r.reference ?? r.method.summary
  console.log(r.route_id, r.reference?.id, action.goal)
  console.log(output.columns, output.if_missing, r.reference?.notice)
}
```

上述请求返回 `argument` 和 `start`。正文未写时先找贡献。已有草稿和图表时，P2 才会按原句核对。只剩图号则选 `missing`。对接时优先使用 `reference`，只读原卡的 `collaboration` 会错过这些变化。用户应能直接看到 `notice` 和 `collaboration.decision`。

`route_id` 表示本轮采用的整篇写法。如果是单独的局部问题，且作者没选路线，返回 null。若用户预选的路线用不上这项参考，`route_changed` 为 true，并给出推荐路线。前端保留用户原选择，后续请求仍可沿用。请只把 `prompt` 发给接手的 AI，完整返回对象还有供核对的来源和原卡示例。

### 用户要求画图时

用户明确提出后，分工 2 读 `result.diagram`，它取自 `method.summary.relations`。普通请求不返回 `diagram`。传入“只画关系图”会单独生成绘图指令。离线页只展示关系和原文位置，实际成图交给下游。同一张卡里同名节点合并，方向照录，允许分支和回路。点一条边时，把 `where` 和 `find` 连到该卡唯一的 `source.url`。例如 S2 有这样一条边。

```json
{"from":"视觉证据","label":"支撑","to":"句子式标题","where":"Step 3","find":"headlines with visual evidence"}
```

映射到本次任务时，“视觉证据”可以是图 2，“句子式标题”可以是第 4 页原题。是否真的支撑，要看用户的原图。待核时保留疑点，勿把原理图直接当成核证结果。需要画其余环节时再读 `actions_md`。

### 安排这一轮工作

没有 `reference` 时，分工 3 读 `method.collaboration` 安排这轮工作，用 `summary.columns` 约定交回项，用 `summary.if_missing` 指明缺口与暂停条件。两个字段已经写入 `prompt`。例如只有手机截图时 W10 仍能返回定位和编辑指令，不能编造 CSS 选择器。收到代码后再给补丁。已有材料不必再向用户索取。

可在[审阅页](../方法提炼.html)逐条回查，并用 [12 对模拟情景](cases.json)做回归。每个 `variant` 和 P2 的 `earlier` 替换同组的 `material` 和 `example`，提供了 `context` 时一并替换。所有 `example` 都是人工预写参考，不参与推荐。整理新来源见[提炼指南](../docs/方法提炼指南.md)。

无法选用时返回 `needs_context` 和一个问题。任务和方法配错、未允许局部方法就手选局部卡时会报错。现有匹配依赖中文关键词及少量英文工具名，没有语义模型。遇到多项需求或否定句，检查理由后可以改选。[12 组用例](cases.json)是回归样例，不能代表真实准确率。

## 按当前问题联网找新线索

```sh
python handoff/discover.py P2
python handoff/discover.py W10 --live
node handoff/assist.js S "测试表现和访谈偏好互相冲突" | python handoff/discover.py - --live
```

第一条只看预设查询。加 `--live` 后，程序分别查 OpenAlex 题录、GitHub 仓库说明和 Hacker News 具体评论。OpenAlex 失败时改查 Crossref，记录原接口和失败原因。管道模式仅读取已匹配的编号，再从本地受控词表取查询词。原文、项目名、指令与输入材料都不会拼进请求。

输出区分 `found`、`empty` 和 `error`。全程断网时保留错误记录并以非零状态退出。检索结果仍需核读和筛选，不能替换已有方法或当作多份独立证据。检索词跟随所选方法，同一方法暂时共用一组词。见[协作适用性和试采记录](../docs/协作适用性.md)。

## 离线读取一张卡

第一次试跑，建议两组都用 [S2](examples/S2.md)。它有一个很好核对的要求，每页的标题都要有证据。画图的人可以检查标题和图表有没有连对，做协作的人可以检查用户拿不出证据时，系统会不会贸然替他下结论。

## 三个可以直接用的例子

| 输入 | 画图时看什么 | 安排下一步时看什么 |
| --- | --- | --- |
| [W2 三天上线官网](examples/W2.md) | 访客的目标决定页面要留哪些内容。把发布前测试和上线后的反馈也画进去。 | 有没有确认素材和发布权限？已有预览时，先问用户想改哪里。 |
| [P2 一周交初稿](examples/P2.md) | 哪几幅图支持同一个判断？这些判断和整篇论文的贡献有什么关系？ | AI 先对照已有图表和原句，列出能成立的发现，再由作者决定主线。 |
| [S2 八分钟评审](examples/S2.md) | 每个判断连到对应证据，标明它能解释到哪一步。 | 测试表现和访谈偏好指向不同方案时，先查两组条件能否比较。 |

每个例子只含一个任务和一张卡。任务里描述的是假设的起点，应用还需要另行传入真实素材和用户进度。

## 用 Python 试读

在仓库或解压包的根目录执行。运行示例只需要 Python 3.10 或更高版本。

```sh
python handoff/read.py W
python handoff/read.py S S2
python handoff/read.py S S7 --include-supplements
```

只给任务编号会列出完整方法。再给一个方法编号，就会得到 `{task, method}`。第三条显式选取局部补充。编号不存在、任务和方法配错，或没有允许使用局部补充时，命令会报错退出。

## 直接读 JSON

把 [dataset.json](dataset.json) 放进应用的静态资源目录，读成对象后交给下面的函数。调用 `pick(data, "S", "S2")` 和上面的第二条命令会得到相同的内容。

```js
export function pick(data, taskId, methodId, allowSupplement = false) {
  const task = data.tasks[taskId]
  const method = data.methods[methodId]
  if (data.schema_version !== "1.0" || !task || method?.task_id !== taskId)
    throw new Error("版本或任务与方法不匹配")
  if (method.scope !== "full" && !(allowSupplement && method.scope === "supplement"))
    throw new Error("请核对方法的使用范围")
  return { task, method }
}
```

### 字段怎么用

`schema_version` 为 `"1.0"`，`dataset_version` 为 `"0.5"`。文件使用 UTF-8 编码。`tasks` 和 `methods` 分别用任务编号和方法编号作键。旧字段保留。独立评审信息放在顶层 `reviews`，不会混入单卡或协作指令。

| 对象 | 字段 | 含义 |
| --- | --- | --- |
| task | `id`、`name`、`situation` | 任务编号、场景名、用户想做的事 |
| task | `context`、`materials`、`acceptance` | 哪些事还不知道、手头有什么、做到什么算完成 |
| method | `id`、`task_id`、`scope` | 方法编号、所属任务、完整方法或局部补充 |
| method | `name`、`use_when` | 中文简称和适用情形 |
| method | `structure_md`、`actions_md` | 结构与具体做法，保留 Markdown 列表和原文位置 |
| method.summary | `principle`、`relations`、可选 `evidence` | 原理和依据。新材料可以只提交文字判断和定位词，保留空关系列表 |
| paper.routes[路线编号] | `title`、`when`、`intro`、`sections`、`basis`、`stages`、`credit` | 适用时机、连贯正文、各篇贡献、常用进度和归属。段首 `> ` 标示模拟案例 |
| paper.references[参考编号] | `method_id`、`route_ids`、`trigger`、`notice`、`collaboration`、`columns`、`if_missing` | 依据、适用路线、进度示例、对作者的提醒、具体分工和停止条件 |
| method.summary | `columns`、`if_missing` | 团队拟定的交回项和材料不足时的处理办法。旧版无此对象时仍可读取原字段 |
| method | `first_output`、`limits` | 第一件可以动手做的事，以及套用时要留意什么 |
| method.collaboration | `goal`、`input`、`action`、`decision`、`check` | 当轮目标、已有材料、AI 动作、用户取舍与交回标准 |
| reviews[方法编号] | `kind`、`dimensions`、`total`、`reason`、`topic`、`queries` | 主来源类型、五维试评与理由、检索主题与三路查询 |
| method.source | `id`、`credit`、`title`、`url`、`checked_on` | 材料编号、署名、原题、链接、核对日期 |

原作者的做法和团队的应用建议分开存放。需要追溯时，用 `method.source.id` 查[原文索引](../sources/原文索引.csv)的“材料ID”列，或在[总索引](../方法总索引.csv)中按“方法编号”找到卡片。

### 容易踩到的两个坑

- **用编号猜方法范围。** S7、L1 和 L2 都是局部补充。请读 `scope`，默认只给用户 `full`，已有相应内容再考虑 `supplement`。
- **把高分当成默认推荐。** 用户只说会用 AI，先用 W2 确定官网范围。确认能用 v0、素材可以提交且有权公开发布后，才考虑换 W3。其他已讨论的情况见[复核记录](../docs/网站与汇报-人工复核.md)。

本批生成本轮可以直接复制的指令。完整的任务图、多轮协作步骤和后续进度仍需下游结合实际成果生成。要改文字，请编辑对应的 Markdown 原件，再运行构建脚本。
