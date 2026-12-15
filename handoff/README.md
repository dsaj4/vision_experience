# 给画图和协作组的接入说明

## 用当前对话生成一次交接

解压后打开[继续协作](../继续协作.html)。有 AI 初稿时，先看原稿哪些地方要保留。页面给出这一轮的目标、可交给 AI 的工作、留给用户的判断和验收办法。确认后把指令复制回原对话。浏览器只在内存中保存输入，不会读取其他窗口。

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
| `context` | 当前进度、希望改动的位置、已确认的条件。仅这段文字用于匹配和权限条件判断。 |
| `material` | 可省略。原话、图表或代码以引用材料传给原对话，不进入检索词。 |
| `method_id` | 可手选同场景的方法。不填则根据进度匹配。 |
| `include_supplements` | 默认为 false。只修局部时可设为 true，仍需满足所选方法的前提。 |

`ready` 表明已组装指令。用 `context`、`material` 和 `method` 接下游，`reason` 解释为何选它，`selection` 区分规则与手选。`prompt` 只用于这一轮。两组都应优先用实际进度，避免把 `data.tasks` 的模拟条件、`first_output` 里的示例数字或 `cases.json` 的参考改稿当成用户材料。

### 一张提炼稿给两组怎么用

分工 2 直接读 `method.summary.relations`。同一张卡里同名节点合并，方向照录，允许分支和回路。点一条边时，把 `where` 和 `find` 连到该卡唯一的 `source.url`。例如 S2 有这样一条边。

```json
{"from":"视觉证据","label":"支撑","to":"句子式标题","where":"Step 3","find":"headlines with visual evidence"}
```

映射到本次任务时，“视觉证据”可以是图 2，“句子式标题”可以是第 4 页原题。是否真的支撑，要看用户的原图。待核时保留疑点，勿把原理图直接当成核证结果。需要画其余环节时再读 `actions_md`。

分工 3 读 `method.collaboration` 安排这轮工作，用 `summary.columns` 约定交回项，用 `summary.if_missing` 指明缺口与暂停条件。两个字段已经写入 `prompt`。例如只有手机截图时 W10 仍能返回定位和编辑指令，不能编造 CSS 选择器。收到代码后再给补丁。已有材料不必再向用户索取。

可在[审阅页](../方法提炼.html)逐条回查，并用 [12 对模拟情景](cases.json)做回归。每个 `variant` 替换同组的 `material` 和 `example`，提供了 `context` 时一并替换。所有 `example` 都是人工预写参考，不参与推荐。整理新来源见[提炼指南](../docs/方法提炼指南.md)。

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

`schema_version` 为 `"1.0"`，`dataset_version` 为 `"0.4"`。文件使用 UTF-8 编码。`tasks` 和 `methods` 分别用任务编号和方法编号作键。旧字段保留。独立评审信息放在顶层 `reviews`，不会混入单卡或协作指令。

| 对象 | 字段 | 含义 |
| --- | --- | --- |
| task | `id`、`name`、`situation` | 任务编号、场景名、用户想做的事 |
| task | `context`、`materials`、`acceptance` | 哪些事还不知道、手头有什么、做到什么算完成 |
| method | `id`、`task_id`、`scope` | 方法编号、所属任务、完整方法或局部补充 |
| method | `name`、`use_when` | 中文简称和适用情形 |
| method | `structure_md`、`actions_md` | 结构与具体做法，保留 Markdown 列表和原文位置 |
| method.summary | `principle`、`relations` | 根据单篇原文概括的原理与关键关系，每条关系附原文位置和查找短语 |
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
