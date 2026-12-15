# 查原文

这里收录的是 40 张入选卡片对应的文章。想核对某个说法，可以在[模拟对话](../继续协作.html)中点击右侧原文标题，也可以到[提炼页](../方法提炼.html)展开“原文做法与出处”，按显示的小节和原文短语查找。卡片的“做法”一节也分别标了原文位置。

[原文索引 CSV](原文索引.csv) 记下了作者、原题、材料编号、文章网址和实际下载地址。归档日期为 2026 年 12 月 13 日。网页和 PDF 共 40 份，项目保留了当日文件的 SHA-256 校验值。网页会更新，两次下载的文件可能不同。

## 在本地阅读

公开交付包自带下表中标为“随包”的 6 份资料。其他 34 份保留原站入口。需要离线查阅时，可以在仓库或交付包的根目录运行以下命令，按编号取回原文。

```sh
python -m pip install -r sources/requirements.txt
python sources/download.py W2 P2 S2
```

省略编号即可处理全部 40 份。完成后打开 `sources/local/index.html`。网页阅读版去掉了脚本、图片和视频，需要看图或演示时请访问原站。`originals` 文件夹保留下载时的原始文件，`status.csv` 记录本地校验结果。原始 HTML 可能加载第三方资源，建议优先用阅读版。

脚本会复用已有文件。网页文件有变化时，会再比对去掉排版和多余空格后的阅读版文字，方便判断是否需要重读。索引中原有的校验值会保留。下载失败或未取得足够正文时，目录仍提供在线入口。

## 核查卡片中的短语

原件齐全后运行以下命令。核查脚本只读本地存档。它先验证原件哈希，再检查各条关系的定位词是否仍能在正文中找到。网页有更新时需要复核对应版本。

~~~sh
python -m pip install PyMuPDF
python sources/audit.py
~~~

P5 的 PDF 文字层无法正常解码，已对照原页图像核读，详见[记录](人工定位.csv)。脚本会检查核读时的原件和关系清单有没有变化。原件或关系变化后，请先重新看原页。关系指纹用该卡的 relations 数组计算，先按键排序并保留中文，采用 Python json.dumps 的默认分隔符，再对 UTF-8 字节计算 SHA-256。

## 随包文件的出处

- P2、P7、S8 保存的是 PLOS 发布的原版 PDF，保留作者、原题、DOI 和许可页。参见 [PLOS 转载说明](https://journals.plos.org/ploscompbiol/s/licenses-and-copyright)和 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。
- P9 来自 [JRaviLab 手册源码](https://github.com/jravilab/lab_docs/blob/main/howto_write_paper.qmd)，仅把文件扩展名换成 Markdown，原项目采用 [CC0 1.0](https://github.com/jravilab/lab_docs/blob/main/LICENSE.md)。
- S5 是英国政府服务手册的正文，按 [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) 转排为 Markdown。Contains public sector information licensed under the Open Government Licence v3.0.
- S6 是 Marcus Andrey 的教程，页脚注明 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。保留原文，时间图改排为列表，练习题改成可勾选的清单。
- P4 和 S3 注明了非商业使用条件。另有 32 份资料未确认允许公开再分发。这 34 份文件只在本地存档，不随公开包分发。原站可能另有图片、代码或引文的使用条件。

索引中的“方法”是项目编号，“材料 ID”用来和筛选表核对。Markdown 副本经过排版时，原始文件和公开副本各有一个校验值。

## 网站开发

| 方法 | 作者或机构 | 原文 | 离线副本 |
| --- | --- | --- | --- |
| [W2](../website-development/dataset/methods/W2.md) | Matt Meazey · Webflow | [7 simple steps to the web design process](https://webflow.com/blog/the-web-design-process-in-7-simple-steps) | 本地保存 |
| [W3](../website-development/dataset/methods/W3.md) | v0 Docs · Vercel | [Quickstart](https://v0.app/docs/quickstart) | 本地保存 |
| [W4](../website-development/dataset/methods/W4.md) | Padding | [Build and publish a one-page site in Framer](https://padding.tech/tutorials/build-a-one-page-site-in-framer) | 本地保存 |
| [W12](../website-development/dataset/methods/W12.md) | AI Tools Guide · 作者标为草稿 | [AI 做网站怎么开始：新手从页面需求到上线检查](https://ai.aporet.com/blog/ai-website-builder-beginner-guide) | 本地保存 |
| [W10](../website-development/dataset/methods/W10.md) | 奇连 AI | [用 AI 从 0 做一个个人网站（实战）](https://iqilian.com/learn/yong-ai-zuo-geren-wangzhan/) | 本地保存 |
| [W5](../website-development/dataset/methods/W5.md) | Alex Huang · 个人实践 | [从零开始免费部署你的个站，只需要一个下午。以及为何你也该试试](https://alex-huang.dev/posts/ai-website-one-day-zh/) | 本地保存 |
| [W8](../website-development/dataset/methods/W8.md) | Amanda Weiner · Wix Blog | [How to make a Wix website in a few easy steps](https://www.wix.com/blog/how-to-make-a-website) | 本地保存 |
| [W9](../website-development/dataset/methods/W9.md) | Mailchimp 帮助中心 | [Create a Landing Page](https://mailchimp.com/help/create-a-landing-page/) | 本地保存 |
| [W6](../website-development/dataset/methods/W6.md) | Kunal Nalawade · freeCodeCamp | [How to Build a Website from Scratch – Start to Finish Walkthrough](https://www.freecodecamp.org/news/how-to-build-a-website-from-scratch-start-to-finish-walkthrough/) | 本地保存 |
| [W11](../website-development/dataset/methods/W11.md) | Abdur Rehman · HixCode | [How to Make a Portfolio Website with HTML & CSS (Free Template)](https://hixcode.com/blog/how-to-make-a-portfolio-website-with-html-and-css/) | 本地保存 |
| [W7](../website-development/dataset/methods/W7.md) | Luke Reimer · Smashing Magazine | [Following A Web Design Process](https://www.smashingmagazine.com/2011/06/following-a-web-design-process/) | 本地保存 |
| [WL1](../website-development/dataset/methods/WL1.md) | Unbounce · Classic Builder 文档 | [Classic Builder Pre-Launch Checklist](https://documentation.unbounce.com/hc/en-us/articles/360038986372-Classic-Builder-Pre-Launch-Checklist) | 本地保存 |
| [WL2](../website-development/dataset/methods/WL2.md) | Christopher Hoeben · DEV Community | [How to Write a High-Converting SaaS Landing Page as a Solo Founder (No Copywriter Needed)](https://dev.to/unfairhq/how-to-write-a-high-converting-saas-landing-page-as-a-solo-founder-no-copywriter-needed-5g8m) | 本地保存 |

## 论文写作

| 方法 | 作者或机构 | 原文 | 离线副本 |
| --- | --- | --- | --- |
| [P2](../paper-writing/dataset/methods/P2.md) | Brett Mensh、Konrad Kording（2017） · PLOS Computational Biology | [Ten simple rules for structuring papers](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1005619) | [随包PDF](open/P2.pdf) |
| [P7](../paper-writing/dataset/methods/P7.md) | John M. Drake、Barbara A. Han（2025） · PLOS Computational Biology | [How to write a scientific paper in fifteen steps](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1013505) | [随包PDF](open/P7.pdf) |
| [P4](../paper-writing/dataset/methods/P4.md) | Elena D. Kallestinova（2011） · Yale Journal of Biology and Medicine | [How to Write Your First Research Paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC3178846/) | 本地保存 |
| [P11](../paper-writing/dataset/methods/P11.md) | Pat Thomson（2020-12-14） · patter | [working up a first draft: a twelve step strategy](https://patthomson.net/2020/12/14/working-up-a-first-draft-a-twelve-step-strategy/) | 本地保存 |
| [P5](../paper-writing/dataset/methods/P5.md) | George M. Whitesides（2004） · Advanced Materials 16，1375–1377 页 | [Whitesides’ Group: Writing a Paper](https://faculty.lsu.edu/mgartia/files/resources/writing_paper_whitesides.pdf) | 本地保存 |
| [P6](../paper-writing/dataset/methods/P6.md) | 陈耀（2023-12-05） · 科学网博客 | [科研论文写作中的7-1-2时间配比](https://blog.sciencenet.cn/home.php?do=blog&id=1412507&mod=space&uid=685476) | 本地保存 |
| [P1](../paper-writing/dataset/methods/P1.md) | Angel Borja（2014） · Elsevier Connect | [11 steps to structuring a science paper editors will take seriously](https://www.elsevier.com/en-gb/connect/11-steps-to-structuring-a-science-paper-editors-will-take-seriously) | 本地保存 |
| [P10](../paper-writing/dataset/methods/P10.md) | 小书虫lq刘 · 小木虫论坛主帖，日期待核 | [论文写作顺序：先写哪部分不卡壳](https://muchong.com/t-16816599-1) | 本地保存 |
| [P12](../paper-writing/dataset/methods/P12.md) | F. Ecarnot、M.-F. Seronde、R. Chopard、F. Schiele、N. Meneveau（2015） · European Geriatric Medicine | [Writing a scientific article: A step-by-step guide for beginners](https://raymondltremblay.github.io/Lab_Botanica_Humacao/PDF/Ecarnot_EGM_HowToWrite.pdf) | 本地保存 |
| [P9](../paper-writing/dataset/methods/P9.md) | JRaviLab · 实验室工作手册，网页未标日期 | [Appendix D — Writing papers](https://jravilab.github.io/lab_docs/howto_write_paper.html) | [随包正文](open/P9.md) |
| [P8](../paper-writing/dataset/methods/P8.md) | Ahir Gopaldas（2016） · Qualitative Market Research | [A front-to-back guide to writing a qualitative research article](https://www.unitec.ac.nz/epress/wp-content/uploads/2011/10/A_Front-to-Back_Guide_to_Writing_a_Qualitative_Research_Article.pdf) | 本地保存 |
| [L2](../paper-writing/dataset/methods/L2.md) | University of Wisconsin–Madison Writing Center · 写作中心指南，网页未标日期 | [Creating a Reverse Outline](https://writing.wisc.edu/handbook/processandstructure/reverseoutlines/) | 本地保存 |
| [L1](../paper-writing/dataset/methods/L1.md) | George D. Gopen、Judith A. Swan（1990） · American Scientist 78，同文教学存档 | [The Science of Scientific Writing](https://www.cs.tufts.edu/comp/105-2016s/readings/sci.html) | 本地保存 |

## 汇报 PPT

| 方法 | 作者或机构 | 原文 | 离线副本 |
| --- | --- | --- | --- |
| [S1](../presentation/dataset/methods/S1.md) | storytelling with data · 工作坊提示库 | [Enhance with AI: prompt library](https://www.storytellingwithdata.com/enhancewithaiprompts) | 本地保存 |
| [S2](../presentation/dataset/methods/S2.md) | Craft of Scientific Communication · Michael Alley 主编 | [Tutorial: Creating an Assertion-Evidence Presentation](https://www.craftscicom.org/ae_tutorial.html) | 本地保存 |
| [S6](../presentation/dataset/methods/S6.md) | Marcus Andrey · UX Research | [Present findings in ten minutes](https://marcusandrey.com/study/research/present-findings-in-ten-minutes.html) | [随包正文](open/S6.md) |
| [S4](../presentation/dataset/methods/S4.md) | Dovetail Editorial Team | [How to present user research insights to C-suite executives](https://dovetail.com/research/presenting-user-research-insights-to-c-suite-executives/) | 本地保存 |
| [S12](../presentation/dataset/methods/S12.md) | Baymard Institute · UX 研究团队经验 | [How to Present UX Research Findings to Get Buy-In From Stakeholders](https://baymard.com/blog/present-ux-research-findings-stakeholder-buy-in) | 本地保存 |
| [S3](../presentation/dataset/methods/S3.md) | Christopher Foy、Chris Musco · MIT EECS Communication Lab | [Slide Presentation](https://mitcommlab.mit.edu/eecs/commkit/slideshow/) | 本地保存 |
| [S5](../presentation/dataset/methods/S5.md) | GOV.UK Service Manual · User research | [Sharing user research findings](https://www.gov.uk/service-manual/user-research/sharing-user-research-findings) | [随包正文](open/S5.md) |
| [S9](../presentation/dataset/methods/S9.md) | Nancy Duarte · Duarte | [Data storytelling techniques that turn numbers into decisions](https://www.duarte.com/blog/four-storytelling-techniques-to-bring-your-data-to-life/) | 本地保存 |
| [S10](../presentation/dataset/methods/S10.md) | 小鱼Quentin · 少数派 Matrix | [写给职场新人的 PPT 演示制作指南](https://sspai.com/post/60859) | 本地保存 |
| [S11](../presentation/dataset/methods/S11.md) | theonline.mba · OMBA 101 | [Presenting Recommendations to Decision Makers](https://theonline.mba/curriculum/business-foundations/units/4/lessons/1) | 本地保存 |
| [S8](../presentation/dataset/methods/S8.md) | Christopher J. Lortie · PLOS Computational Biology | [Ten simple rules for short and swift presentations](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1005373) | [随包PDF](open/S8.pdf) |
| [S7](../presentation/dataset/methods/S7.md) | BYMD · 人人都是产品经理 | [大厂B端/G端数据可视化项目如何做设计评审 &#124; 人人都是产品经理](https://www.woshipm.com/pd/6051654.html) | 本地保存 |
| [SL1](../presentation/dataset/methods/SL1.md) | VirtualInterview.ai · DEV Community | [How to Rehearse Presentation Q&A with AI: A 3-Round Method (2026)](https://dev.to/virtualinterviewai/how-to-rehearse-presentation-qa-with-ai-a-3-round-method-2026-4l1i) | 本地保存 |
| [SL2](../presentation/dataset/methods/SL2.md) | Phil Nash · DEV Community | [5 quick tips for giving better presentations](https://dev.to/philnash/5-quick-tips-for-giving-better-presentations-2j0f) | 本地保存 |
