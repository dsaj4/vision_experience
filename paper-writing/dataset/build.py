"""从 Markdown 原件和 P-0.1 记录生成阅读页、目录及组内筛选表。无需网络。"""
from __future__ import annotations
import csv
import sys
import json
import re
from collections import Counter
from html import escape
from pathlib import Path
from markdown_it import MarkdownIt

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parents[1]))
from handoff.extract import reading_copy
POOL = BASE.parent / 'calibration' / 'scores.jsonl'
md = MarkdownIt('commonmark', {'html': False})
VERSION = 'P-0.2'

# 本轮只调整覆盖范围。由原池 ID 关联，不依赖行序。
COVER = {
    '093A2296': (1, '只讨论起笔顺序。'),
    '0254E271': (1, '书评概括编排，没有展开从材料到稿件的操作。'),
    '92709193': (1, '覆盖到写作计划，缺少起草与完成路径。'),
    'B43A5088': (1, '集中判断是否适合发表。'),
    '8C1E3665': (1, '只给研究开始前的预写办法。'),
    'A341A7E5': (1, '可读样章限于结构分类。'),
    'CE9023E5': (1, '解决如何起笔。'),
    'B170C2E1': (1, '处理起草前的材料组织。'),
    'B34EA197': (1, '覆盖多个章节，但提供的是查稿清单，依赖已有稿。'),
    '8119C6C3': (2, '完整走过材料积累、提纲、写稿和复查。课程论文的作业要求需替换为实证报告要求。'),
    '6F21DE4E': (2, '从检索到起草、删改和引证。迁移时需补实验图表与方法核对。'),
    'C7104AB0': (2, '从定计划、起草、反馈到修改。迁移时把投稿目标改为导师审阅。'),
    'B069CC70': (2, '从旧稿规划到各节重写和修订。须有会议稿，当前情景未提供。'),
    'DDD53621': (2, '研究问题到质性发现、贡献和全稿反馈均完整。有质性材料时才能直接使用。'),
    '2A5F4ABC': (2, '从研究材料到分段写作、修订和引文。用于实验稿需补各图与主张的对应。'),
}
# 顺序用于选读，依据任务中的实际卡点，不按热度或总分排列。
GUIDE = {
    'P2': ('主线未定', '论证关系', '临时标题与图表判断', '有多个结果，需要挑出一个有证据的贡献'),
    'P7': ('解释不稳', '两组配对', '方法与结果、疑点与回应', '已有暂定主张，担心解释经不起质疑'),
    'P4': ('难以下笔', '提纲展开', '两级提纲和方法段', '实验记录清楚，面对空白文档很难起步'),
    'P11': ('素材零散', '文字块重排', '按问题分组的笔记和待补材料', '还说不出中心句，先从笔记中寻找主线'),
    'P5': ('需导师把关', '提纲反馈', '待审图表提纲', '成稿前可以约导师讨论，想降低返工'),
    'P6': ('时间紧', '时间分配', '图表草稿和待补材料', '过早润色让初稿迟迟无法完成'),
    'P1': ('顺序不清', '图表起笔', '图表组与方法正文', '已经知道要讲什么，想从图表开始写'),
    'P10': ('卡在引言', '从观察倒推', '逐图结果句', '能说清每张图，想从观察直接动笔'),
    'P12': ('指标很多', '跨章节对应', '目标与所报结果对照表', '担心研究目标、测量和结果互相错位'),
    'P9': ('需要追溯', '并行整理', '图表、文字与分析文件对照', '保留分析记录，需要合作者复核'),
    'P8': ('另有质性材料', '问题与发现呼应', '可追溯的质性解释', '有可用观察或访谈材料，需解释行为'),
    'L2': ('草稿结构', '反向提纲', '段落功能清单', '已写出草稿，需要排查重复与错序'),
    'L1': ('句段表达', '信息位置', '原段与改写段', '已有文字，读者仍难找到重点'),
}

def read(path):
    return path.read_text(encoding='utf-8').strip()

def score(r):
    """证据不足不核定分数。局部加分始终与整稿主分分栏。"""
    if r['level']!='A':
        return None, None, None, '待补原文', ''
    ds=r['scores'].copy()
    ds[0],note=COVER.get(r['id'],(ds[0],''))
    completeness,action,evidence,fix,example=ds
    total=sum(ds)
    bonus=0
    if completeness==1:
        total=min(5,total)
        if action and fix:
            bonus=2 if sum(ds[1:])>=7 else int(sum(ds[1:])>=6)
        group='局部优选' if bonus else '局部参考' if total>=4 else '暂缓'
    elif not completeness:
        group='暂缓'
    elif action==2 and evidence and fix and total>=7:
        group='整稿候选'
    else:
        group='整稿待复核'
    return ds,total,bonus,group,note

def load_cards(index):
    assert {p.stem for p in (BASE/'methods').glob('*.md')}==set(GUIDE)
    cards={}
    for code,(tag,shape,product,when) in GUIDE.items():
        path=BASE/'methods'/(code+'.md')
        text=read(path)
        heading,lead,origin,body=text.split('\n\n',3)
        assert heading.startswith('# '+code+' · ') and lead.startswith('> ')
        title=heading.split(' · ',1)[1]
        sid,=re.findall(r'材料 ' + chr(96) + r'([A-Z0-9]{8})' + chr(96),origin)
        urls=re.findall(r'\]\((https?://[^)]+)\)',text)
        r=index[sid]
        assert urls==[r['source']] and not r['supplement'],(code,urls,r['source'])
        assert re.findall('^## (.+)$',body,flags=re.M)==['结构','做法','用于任务 P','接着当前对话做'],code
        assert '**注意**' in body and '**先试试**' in body
        ds,total,bonus,group,_=score(r)
        assert group==('整稿候选' if code.startswith('P') else '局部优选'),(code,group)
        assert sid not in cards
        cards[sid]=dict(code=code,title=title,lead=lead[2:],origin=origin,body=body,
            src=urls[0],tag=tag,shape=shape,product=product,when=when,
            main=total,bonus=bonus,channel=r['channel'],raw=text)
    assert len({c['src'] for c in cards.values()})==len(cards)
    return cards

def export_table(rows,cards):
    groups=Counter()
    with (BASE/'材料筛选.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['材料ID','首批方法','原始材料标题','来源渠道','读取范围','建议用途','主分/10','局部加分（独立）','整稿完整性','可执行性','论点与证据','检查与修正','示例','完整性复核或迁移条件','原文位置','P-0.1 初评依据','P-0.1 原分','核对出处','关联材料','版本'])
        for r in rows:
            sid=r['id']
            ds,total,bonus,group,note=score(r)
            groups[group]+=1
            if sid=='96C34EB2':
                note='2026-12-13 回查更正。主帖质疑提前定稿全部图表，回帖建议用草图推演。原初评误读了主帖，保留原轮等级与空分。见协作适用性说明。'
            if r['supplement']:
                note+=' 合读了两份资料，本批单篇提取暂缓。'
            vals=[sid,cards.get(sid,{}).get('code',''),r['title'],r['channel'],r['level']+' '+r['scope'],group,total,bonus,
                  *(ds or ['']*5),note,r['locator'],r['reason'],r['total'],r['source'],r['supplement'],VERSION]
            w.writerow(["'"+v if isinstance(v,str) and re.match(r'^\s*[=+@-]',v) else v for v in vals])
    return groups

def export_guide(cards,groups):
    text=['# 论文写作方法集 · P-0.5', '', '[先读四条完整写作路线](../../继续协作.html#P)　·　[按进度继续写](../../继续协作.html#work)　·　[整理依据](../../docs/从原文到写作路线.md)',
        '[把当前进度交给 AI](../../继续协作.html#P)　·　[协作适用性](../../docs/协作适用性.md)',
        '**[打开离线阅读页](论文写作方法集.html)**　·　[共同任务](任务-P.md)　·　[全部材料筛选表](材料筛选.csv)　·　[本轮规则与使用说明](使用说明.md)',
        '实验做完了，一周后就要交稿。几张图串不起来，先看 [P2](methods/P2.md)。同一个结果能有好几种解释，试试 [P7](methods/P7.md)。已经想清楚要讲什么，文档却还是空的，可以从 [P4](methods/P4.md) 开始。',
        '## 11 套整稿方法',
        '每张卡只讲一篇原文里的做法。中文名方便选读，括号里的章节和规则编号方便回查。下表按遇到的难题来排。']
    for local in (False,True):
        if local:
            text+=['## 2 项局部补充','已有稿件后按需使用。主分和局部加分分开显示。']
        lines=['| 方法 | 适合什么情况 | 结构 | 可以先写出什么 | 主分 |'+(' 局部加分 |' if local else ''),
               '|---|---|---|---|---:|'+('---:|' if local else '')]
        for a in cards.values():
            if a['code'].startswith('L')!=local: continue
            lines.append('| [{code} · {title}](methods/{code}.md) | {when} | {shape} | {product} | {main} |'.format(**a)+(' +'+str(a['bonus'])+' |' if local else ''))
        text.append('\n'.join(lines))
    text+=['## 本轮取舍',
           '本组沿用原计划的 P1、P2 编号。P3 所用的 Prieto 流程分上下篇，Schimel 的书和配套练习也曾合读，均留到后续处理。编号不是排名。',
           ' · '.join(f'{g} {groups[g]}' for g in ['整稿候选','整稿待复核','局部优选','局部参考','暂缓','待补原文'])+'。整稿候选只表示符合本轮选择规则。首批优先保留出发点和组织方式不同、可独立追溯的方案。',
           '跨学科使用不扣分。比如 P8 得分高，但需要真实的访谈或观察记录。手里只有行为指标时，换一种用得上的方法更合适。']
    (BASE/'README.md').write_text('\n\n'.join(text)+'\n',encoding='utf8',newline='\n')

def export_html(cards):
    task=read(BASE/'任务-P.md')
    # 交接给下游时，只带共同情景、可用材料和验收要求。
    task_only=task.split('**当前选择**',1)[0].rstrip()
    assert '交付标准' in task_only and task_only!=task
    menu=[]; content=[]; choices=[]
    for entry in cards.values():
        code=entry['code']
        if code in ('P2','P11','L2'):
            menu.append('<h3>'+{'P2':'先比较这三份','P11':'更多整稿方法','L2':'已有草稿时'}[code]+'</h3>')
        label=escape(entry['tag'])
        name=escape(entry['title'])
        menu.append(f'<button data-key="{code}"><b>{code}</b><span>{label}</span></button>')
        choices.append(f'<option value="{code}">{code} · {label}</option>')
        pts=f"主分 {entry['main']} / 10"
        if entry['bonus']:
            pts+=f"　局部另计 +{entry['bonus']}"
        head='<div class="meta"><span>'+code+'　·　'+escape(entry['shape'])+'</span><span>'+pts+'</span></div>'
        body=md.render(reading_copy(entry['body'])).replace('<h2>用于任务 P</h2>','<h2>用于任务 P　<small>结合本次任务</small></h2>')
        ref=md.render(entry['origin']).replace('<a href=', '<a rel="noopener noreferrer" target="_blank" href=')
        markup=head+f'<h2 class="name">{name}</h2><p class="lead">{escape(entry["lead"])}</p>'
        markup+=body+'<div class="src">'+ref+'</div>'
        tip='结构和做法根据原文整理。任务用法与 AI 分工由团队拟定。'
        raw=task_only+'\n\n---\n\n'+tip+'\n\n'+reading_copy(entry['raw'])
        content.append(f'<template id="card-{code}">{markup}</template><textarea hidden id="text-{code}">{escape(raw)}</textarea>')
    template=read(BASE/'reader.html.in')
    for key,value in dict(CARDS=''.join(content),MENU=''.join(menu),OPTIONS=''.join(choices),TASK=md.render(task.split('\n\n',1)[1])).items():
        assert template.count('@@'+key+'@@')==1
        template=template.replace('@@'+key+'@@',value)
    (BASE/'论文写作方法集.html').write_text(template,encoding='utf8',newline='\n')

if __name__=='__main__':
    rows=[json.loads(x) for x in read(POOL).splitlines()]
    idx={r['id']:r for r in rows}
    assert len(rows)==len(idx) and set(COVER)<=set(idx)
    assert all(idx[sid]['level']=='A' for sid in COVER)
    cards=load_cards(idx)
    groups=export_table(rows,cards)
    export_guide(cards,groups)
    export_html(cards)
    print('Checked',len(cards),'single-source entries.',len(rows),'pool entries.',dict(groups))
