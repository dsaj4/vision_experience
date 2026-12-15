"""Build both portable readers and indexes from the reviewed Markdown and CSV."""
import csv
import sys
import re
from hashlib import sha1
from html import escape
from pathlib import Path
from markdown_it import MarkdownIt

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(ROOT))
from handoff.extract import reading_copy
MD = MarkdownIt("commonmark", {"html": False})
FIELDS = ["交付物完整性", "可执行性", "目标与依据", "检查与修正", "可对照示例"]
CONFIG = {
    "W": ("website-development", "网站开发", "简介、截图和试用链接已备，三天内交公开网址",
          "W2 W3 W4 W12 W10 W5 W8 W9 W6 W11 W7 WL1 WL2"),
    "S": ("presentation", "汇报 PPT", "两套原型的测试与访谈已备，八分钟内请团队决定试点",
          "S1 S2 S6 S4 S12 S3 S5 S9 S10 S11 S8 S7 SL1 SL2"),
}

def read(p):
    return p.read_text(encoding="utf-8-sig").strip()

def check_row(row):
    link = row["原链接"]
    assert link.startswith(("https://", "http://")) and row["判断理由"]
    assert sha1(link.encode()).hexdigest()[:8].upper() == row["材料ID"]
    if row["可见程度"] in ("B", "C"):
        assert not any(row[k] for k in FIELDS + ["主分", "局部另计", "方法编号"])
        return
    assert row["可见程度"] == "A"
    v = [int(row[k]) for k in FIELDS]
    assert all(0 <= n <= 2 for n in v)
    a, b, c, d, _ = v
    rest = sum(v[1:])
    main = min(5, sum(v)) if a == 1 else (sum(v) if a else 0)
    bonus = (int(rest >= 6) + int(rest >= 7)) if a == 1 and b and d else 0
    assert main == int(row["主分"]) and bonus == int(row["局部另计"])
    if row["方法编号"]:
        assert (a == 2 and b == 2 and main >= 7 and c and d and row["去向"] == "完整入选") or (
            a == 1 and bonus and row["去向"] == "局部入选")
        assert all(row[k] for k in ("阅读导航", "组织结构", "首个产物"))

def load_cards(folder, x, order):
    with (folder/"材料筛选.csv").open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == len({r["材料ID"] for r in rows})
    for r in rows:
        check_row(r)
    chosen = [r for r in rows if r["方法编号"]]
    cards = {r["方法编号"]: r for r in chosen}
    assert len(order) == len(set(order)) == len(chosen)
    assert set(cards) == set(order) == {p.stem for p in (folder/"methods").glob("*.md")}
    assert all(cards[k]["去向"] == "完整入选" for k in order[:3])
    for k in order:
        r = cards[k]
        raw = read(folder/"methods"/(k+".md"))
        title, lead, ref, body = raw.split("\n\n", 3)
        assert title.startswith("# "+k+" · ") and lead.startswith("> ")
        assert re.findall(r"^## (.+)$", body, re.M) == ["结构", "做法", "用于任务 "+x, "接着当前对话做"]
        assert body.startswith("## 结构\n\n**"+r["组织结构"]+"。**")
        assert all(body.count(t) == 1 for t in ["**先试试**", "**注意**"])
        assert len(re.findall(r"^- .+（[^（）]+）$", body.split("## 做法")[1].split("## 用于任务")[0], re.M)) >= 3 and "待补原文" not in raw
        assert raw.count("](http") == 1 and ref.startswith("**来源**")
        assert f"[{r['原题']}]({r['原链接']})" in ref and r["材料ID"] in ref
        assert r["作者或机构"] in ref and r["核对日期"] in ref
        r.update(raw=raw, title=title.split(" · ", 1)[1], lead=lead[2:], ref=ref, body=body)
    return cards, len(rows), sum(r["可见程度"] == "A" for r in rows)

def build(x):
    dirname, name, task_line, seq = CONFIG[x]
    base, order = ROOT/dirname/"dataset", seq.split()
    task = read(base/f"任务-{x}.md")
    task_only, guidance = task.split("**当前选择**　")
    assert "**交付标准**" in task_only and "**使用边界**" in guidance
    cards, total, scored = load_cards(base, x, order)
    full = [k for k in order if cards[k]["去向"] == "完整入选"]
    local = [k for k in order if cards[k]["去向"] == "局部入选"]
    assert order == full + local
    title = task.splitlines()[0].split(" · ", 1)[1]
    fname = name.replace(" ", "")+"方法集.html"
    intro = guidance.split("\n\n")[0]
    heading = name + (" " if x == "S" else "") + "方法集"
    index = [f"# {heading} · {x}-0.5", "", task.split("\n\n")[1], "",
        f"[把当前进度交给 AI](../../继续协作.html#{x})　·　[协作适用性](../../docs/协作适用性.md)", "",
        f"[打开离线阅读页]({fname})　·　[共同任务](任务-{x}.md)　·　[使用说明](使用说明.md)　·　[材料筛选表](材料筛选.csv)",
        "", intro, "", f"本批有 {len(full)} 套完整方法和 {len(local)} 项局部补充。筛选表收录 {total} 条线索，其中 {scored} 条有足够的正文可供评分，其余 {total-scored} 条暂时留空。下面按使用场合选。"]
    menu, options, contents = [], [], []
    sections = {full[0]:"先比较这三份", full[3]:"更多完整方法", local[0]:"局部补充"}
    for k in order:
        r = cards[k]
        is_local = k in local
        if k in sections:
            index += ["", "## "+sections[k], "", "| 当前难点 | 方法 | 结构 | 可以先做出什么 | 主分 | 局部另计 |",
                      "| --- | --- | --- | --- | --- | --- |"]
            menu.append(f"<h3>{sections[k]}</h3>")
        name_md = f"[{k} {r['title']}](methods/{k}.md)"
        extra = "+"+r["局部另计"] if is_local else "—"
        index.append(f"| {r['阅读导航']} | {name_md} | {r['组织结构']} | {r['首个产物']} | {r['主分']} | {extra} |")
        tag = escape(r["阅读导航"])
        flag = " data-local" if is_local else ""
        menu.append(f'<button data-key="{k}"{flag}><b>{k}</b><span>{tag}</span></button>')
        options.append(f'<option value="{k}">{k} · {tag}</option>')
        kind = "局部补充" if is_local else "完整方法"
        pts = f"主分 {r['主分']} / 10" + (f"　局部另计 {extra}" if is_local else "")
        head = f'<div class="meta"><span>{k}　·　{kind}　·　{escape(r["组织结构"])}</span><span>{pts}</span></div>'
        intro_card = f'<h2 class="name">{escape(r["title"])}</h2><p class="lead">{escape(r["lead"])}</p>'
        part = "用于任务 "+x
        body = MD.render(reading_copy(r["body"])).replace(part+"</h2>", part+"　<small>结合本次任务</small></h2>")
        detail = "　".join(f"{field} {r[field]}" for field in FIELDS)
        why = f'<details class="grade"><summary>为什么这样评分</summary><small>{detail}</small><p>{escape(r["判断理由"])}</p></details>'
        ref = MD.render(r["ref"]).replace("<a href=", '<a rel="noopener noreferrer" target="_blank" href=')
        tip = f'这是一项{kind}。结构和做法根据原文整理。任务用法与 AI 分工由团队拟定。'
        raw = task_only.rstrip()+"\n\n---\n\n"+tip+"\n\n"+reading_copy(r["raw"])
        contents.append(f'<template id="card-{k}">{head}{intro_card}{body}{why}<div class="src">{ref}</div></template>'
                        f'<textarea hidden id="text-{k}">{escape(raw)}</textarea>')
    index += ["", "局部加分单独看，不计入主分。想对比两种做法，可以打开阅读页并排看。点击复制时，只会带上本次任务和你选的那张卡。", ""]
    (base/"README.md").write_text("\n".join(index), encoding="utf8", newline="\n")
    parts = dict(X=x, NAME=name, TITLE=title, SUMMARY=task_line, NMAIN=str(len(full)), NLOCAL=str(len(local)),
                 MENU="".join(menu), OPTIONS="".join(options), TASK=MD.render(task.split("\n\n",1)[1]), CARDS="".join(contents))
    page = re.sub(r"@@([A-Z]+)@@", lambda m:parts[m.group(1)], read(TOOLS/"reader.html.in"))
    assert "@@" not in page and "任务 P" not in page and "论文写作" not in page
    (base/fname).write_text(page+"\n", encoding="utf8", newline="\n")
    print(name, "候选",total, "已评分",scored, "完整",len(full),"局部",len(local))

if __name__ == "__main__":
    for scenario in CONFIG:
        build(scenario)
