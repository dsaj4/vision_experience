# VisionTree · 对照原文看方法

## 从自己的情境出发

在本工作区运行 `.\.venv\Scripts\python.exe -X utf8 -m visiontree`，打开[空白新对话](http://127.0.0.1:8765/)。输入要做的事，再补充或更正条件。右栏可以逐步核查出处、查看留给你判断的地方，或复制给 AI 的协作参考。联网需要服务端模型配置，详见[启动、隐私与接口](docs/实时发现.md)。

## 模拟 Codex 双栏演示

下载 [0.5.2 离线包](vision-experience-0.5.2.zip)，解压后双击[继续协作](继续协作.html)。默认展示中国近代增长论文。左下角「全部回放」有 15 组实测案例、19 轮对话，包含[校史馆音频目录](继续协作.html#demo-new-domain)、[更正为人口增长](继续协作.html#demo-topic-rounds)和[建站权限变化](继续协作.html#demo-web-rounds)。多轮案例点「继续回放」。回放中的解说与协作建议经过整理，页面不执行实时检索。

右侧「执行步骤」分开显示历史检索记录和接下来的人机分工。「交付内容」可查看方法组成、按需附上建模关系、复制协作指令和表头、下载 JSON。未通过校订或来源回读失败时暂停交付。[旧版离线包](vision-experience-0.5.1.zip)仍可单独使用。

从[论文写作](继续协作.html#P)、[网站开发](继续协作.html#W)或[汇报 PPT](继续协作.html#S)进入。在输入框下方切换情境，也可以写一句自己的进度，按回车在本地匹配。手机上点“查看匹配”读右栏。示例对话预先编写，新输入按本条消息匹配，不上传材料或调用模型。

[协作指令工具](协作工具.html#work)和[原文提炼工具](方法提炼.html)留在右上角菜单中。

[查看双栏展示预览](docs/阶段一展示预览.png)

## 四种写论文的思路

| 我手里有什么 | 先读哪一条 |
| --- | --- |
| 有好几张图，讲不清共同发现 | [以核心贡献组织全文](paper-writing/routes/argument.md) |
| 有实验记录和散落的笔记 | [从研究材料逐步写出初稿](paper-writing/routes/notes.md) |
| 图表排好了，拿不定先写哪一节 | [从图表倒推论文内容](paper-writing/routes/figures.md) |
| 要和导师商量文章重点 | [通过反馈反复完善提纲](paper-writing/routes/feedback.md) |

四条路线是团队根据单篇原文整理的写法。用同一个模拟研究走一遍，可以看到不同作者把力气花在哪里。13 篇来源提供 21 条[按进度选用的参考](paper-writing/协作参考.md)，其中 8 条针对同一来源在不同进度下的用法。原卡的评分照旧。[整理方法和试读安排](docs/从原文到写作路线.md)另列。

打开[第一条路线](协作工具.html#P)，点“用我的材料继续写”，再点“核对结论”。把“同一方法，换一项条件”依次切到“还没有初稿”“原情景”和“只剩图号”。三次都用 P2，分别得到归纳主线、局部修订和暂缓核实的协作指令。复制前可核对指令，模拟参考改稿只用于演示。

## 审阅或提炼一篇经验

先看 [S2 的两组测试记录](方法提炼.html#S2)。展开“原文做法与出处”，可以核对教程中的位置。再往下切换“已核实可比”，看标题里能多说哪一句，哪件事仍要留给用户决定。40 张卡都能查依据和交回物，其中 12 张有一对预写的模拟案例。

想处理刚找到的文章，打开[提炼新材料](方法提炼.html#new)。填入出处、正文和用户进度，复制指令给获准使用的模型，再把草稿贴回来核查短语。页面不自动请求模型或写入方法库。具体提炼过程、与 VisionHub 的对照和人工复核办法见[方法提炼指南](docs/方法提炼指南.md)。也可以直接用[单篇提炼指令](docs/单篇提炼指令.md)。

## 用[协作工具](协作工具.html#work)接着现有成果做

1. 选网站、论文或汇报，写一句现在的进度。比如“AI 写完了结果段，但我怕结论超出了图表能证明的范围”。
2. 贴上可以分享的材料，原来的 AI 对话里已有就留空。先看建议让 AI 做什么、哪些判断留给自己、结果要怎么查。
3. 点“查看并编辑指令”，复制回原对话。也可以换一个方法，再看这轮会拿到什么。缺少材料时先做能核查的部分。

第一次打开可以试用 12 组模拟材料。参考改稿提前写好，只在示例匹配时展示。自己的输入留在本页，不自动提交给任何模型。页面按规则匹配，联网发现新线索是[独立的命令行操作](handoff/README.md)。

## 选整套路线，还是只改眼前这一步

我们给这三个问题各选了 11 种完整做法，另收了 7 个专门解决某一步的办法。每张卡只讲一篇原文。你可以直接试一张，也可以把两种方法放在一起，看看哪种更适合手头的材料。

[协作适用性与试采记录](docs/协作适用性.md)　·　[查原文](sources/README.md)　·　[看全部 40 张卡](方法总索引.csv)　·　[给开发同学的说明](handoff/README.md)

主分记录一篇原文能把完整任务带到哪一步。协作分单独评价它能否让 AI 接着已有成果做。例如 [L2](handoff/examples/L2.md)可以直接找出草稿里的重复段，但只管局部修订。局部方法要手动允许。两种评分和局部加分分别保留。

## 先看哪一张

| 你正在做的事 | 先试一张 | 什么时候换 |
| --- | --- | --- |
| [三天内上线单页官网](website-development/dataset/README.md) | [W2 先定哪些内容不做](handoff/examples/W2.md) | 想做的内容已经定了，也能用 v0 公开发布，就看 [W3](website-development/dataset/methods/W3.md)。 |
| [一周内交论文初稿](paper-writing/dataset/README.md) | [P2 看几张图共同支持什么结论](handoff/examples/P2.md) | 已经能说清主张，但同一结果还有别的解释，试试 [P7](paper-writing/dataset/methods/P7.md)。 |
| [用八分钟汇报两套原型](presentation/dataset/README.md) | [S2 检查每页标题有没有证据](handoff/examples/S2.md) | 还不清楚听众在意什么，可以看 [S1](presentation/dataset/methods/S1.md)。已经有了建议，试讲总超时，就看 [S6](presentation/dataset/methods/S6.md)。 |

打开各场景 `dataset` 里的 HTML，可以并排比较、复制示例与方法。已有网站预览时试试 [W10](handoff/examples/W10.md)。点“用我的材料继续”会带着选中的方法进入协作页，示例里的任务条件不会跟过去。

三个任务都是给团队试用的例子。卡片里的“结构”和“做法”来自原文，括号里标了出处。“用于任务”和“接着当前对话做”是团队建议，尚未用真实项目做效果评估。

## 想核对原文

[原文目录](sources/README.md)把 40 张卡和文章一一对应起来。公开包附有 6 份可再分发的原文。其余 34 份保留原站链接和本地下载方式。比如要找 W2 的第 3 步，先点进原文，找到讲站点图和线框的那一节。

全部筛选记录有 524 条，里面也有课程目录和图书题录。想看哪些读过正文、为什么选这几篇，请查[网站](website-development/dataset/材料筛选.csv)、[论文](paper-writing/dataset/材料筛选.csv)和[汇报](presentation/dataset/材料筛选.csv)的筛选表。

## 给接入的同事

已有用户进度时，两组都可以调用 [assist.js](handoff/assist.js) 里的 `prepare`，接收同一份当前任务、选用理由、方法和本轮指令。只需查单卡时，读 [dataset.json](handoff/dataset.json) 或用 Python 3.10 以上版本运行下面的例子。

```sh
python handoff/read.py W
python handoff/read.py W W2
python handoff/read.py P P2
python handoff/read.py S S2
```

第一条列出网站的完整方法。其余每条各返回一个任务和一张卡。要按用户进度接手，请调用 `prepare`。论文优先读 `result.reference`，其中有本轮动作、交回内容、停止条件和要让作者知道的取舍。只有明确要求画图时才使用返回的 `diagram`。

S7 是个容易选错的例子。它能帮你把评审会开好，却没讲怎么把两套测试结果做成一份汇报。所以 S7 只在已有比较内容时使用，读取命令是 `python handoff/read.py S S7 --include-supplements`。[查看当时的三项复核决定](docs/网站与汇报-人工复核.md)。

## 更新资料

论文路线改 `paper-writing/routes/`，对应的分工改 `paper-writing/协作参考.md`。修改单篇时先改卡片和相应的筛选记录，再生成阅读页和交付包。协作评分改 [协作评审.csv](handoff/协作评审.csv)。下载仓库后只想检查文件是否齐全，直接运行最后两条命令即可。下载原文是[单独的一步](sources/README.md)，构建和测试都可以离线完成。装有 Node.js 时，测试还会检查浏览器共用的匹配逻辑。

```sh
python -m pip install -r requirements.txt
python paper-writing/dataset/build.py
python dataset-tools/build.py
python dataset-tools/pack.py
python dataset-tools/pack.py --check
python -m unittest discover -s tests
```

[采集与构建说明](dataset-tools/README.md)　·　[论文的历史评审](paper-writing/README.md)　·　[分工计划](docs/experience-discovery-plan.md)
