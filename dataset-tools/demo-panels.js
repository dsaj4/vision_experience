// The three views are always derived from the same selected turn.
function action(text, onClick, style='secondary', symbol='') {
  const b=node('button',text)
  b.type='button'; b.className=style; b.onclick=onClick
  if (symbol) b.prepend(icon(symbol))
  return b
}
function line(tag, text, style='muted') {
  const x=node(tag,text); x.className=style; return x
}
function group(...items) {
  const x=line('div','','row'); x.append(...items); return x
}
function linkTo(source) {
  const a=node('a',source.title)
  a.href=source.url; a.target='_blank'; a.rel='noopener noreferrer'
  a.append(icon('ext')); return a
}
function heading(box,text) {
  const section=line('section','','divided')
  section.append(line('h3',text,'section'))
  box.append(section)
  return section
}
function head(box, caption, title, text) {
  box.replaceChildren(line('div',caption,'caption'),node('h2',title))
  if (text) box.append(line('p',text))
}
function fold(label,style='') {
  const d=line('details','',style)
  d.append(node('summary',label)); return d
}
function moveTo(view, id, ref) {
  showPane('source')
  showMatch(view,id)
  const p=ref && $('origins').querySelector('[data-ref="'+ref+'"]')
  if (p) {
    p.classList.add('target')
    p.scrollIntoView({block:'center',behavior:'instant'})
    p.focus({preventScroll:true})
  } else $('reading').focus({preventScroll:true})
}
function forward(box,label,where) {
  const b=action(label,()=>moveTo(current,where),'secondary')
  b.append(icon('right'))
  const row=group(b); row.classList.add('bottom')
  box.append(row)
}
function statusHeadline(v) {
  if(v.hold) return '等待重新核对来源'
  if(v.status==='needs_context') return '还需要一点信息'
  if(v.status==='synthesis_error') return '应用建议未通过校订'
  return '本轮没有完整方法'
}
function renderMethod(v) {
  $('empty').hidden=!!v.job
  $('paper').hidden=!v.job
  $('methodNext').replaceChildren()
  if (!v.job) {
    $('emptyTitle').textContent=statusHeadline(v)
    $('question').textContent=v.reason.includes('局部方法')?'在左侧允许局部修订后，再查看相应的原文与做法。':v.reason
  } else {
    const label=v.hold?'回读待核':v.scope==='supplement'?'仅作局部补充':v.relations?'已审方法':'实测提炼 · 待审'
    $('badge').replaceChildren(line('span',label,'badge'),node('span','·'),
      node('span',v.sources.length+' 篇来源'),node('span','·'),node('span',v.mode==='replay'?'回放解说':'团队整理'))
    $('methodTitle').textContent=v.name
    $('principle').textContent=v.principle || v.fit
    $('steps').replaceChildren()
    const steps=v.display || v.steps.map(p=>[p.title,p.claim])
    steps.forEach(([title,claim],i)=>{
      const li=node('li')
      if(title) li.append(node('h3',title))
      const p=node('p',claim)
      if(!v.relations) {
        const entry=v.steps[i], b=action(entry.ref,()=>moveTo(v,'method',entry.ref),'cite','source')
        b.title='核对 '+entry.where
        li.append(b)
      }
      li.append(p); $('steps').append(li)
    })
    $('routeLink').hidden=!v.result?.route_id
    if(v.result?.route_id) $('routeLink').replaceChildren('阅读完整写作路线',icon('right'))
    $('caseNote').textContent=v.note
    renderOrigins(v)
  }
  forward($('methodNext'),'查看执行步骤','work')
}
function renderOrigins(v) {
  const rest=$('otherPoints')
  rest.replaceChildren()
  $('passage').classList.remove('target')
  delete $('passage').dataset.ref
  $('local').hidden=true
  $('local').removeAttribute('href')
  $('translation').hidden=false
  v.sources.forEach((s,i)=>{
    const live=s.origin==='live'
    const points=live?v.steps.filter(p=>p.source===s.key):[{quote:s.quote,where:s.where}]
    const caption=live?s.credit+' · '+(s.recheck==='matched'?'已回读':'回读待核'):s.credit
    if(i===0){
      $('originCaption').textContent=live?'主来源 · 原文定位':'原文依据'
      $('location').textContent=live?s.key:points[0].where
      $('sourceLink').replaceChildren(s.title,icon('ext'))
      $('sourceLink').href=s.url
      $('author').textContent=caption
      if(s.copy){
        $('local').hidden=false
        $('local').href=s.copy
        $('local').replaceChildren(s.copy.endsWith('.pdf')?'阅读 PDF':'离线原文',icon('ext'))
      }
    } else {
      const h=node('h3'); h.append(linkTo(s))
      rest.append(h,line('div','补充来源 · '+caption,'byline'))
    }
    points.forEach((p,j)=>{
      const explain=live?p.ref+'  ·  '+p.where:s.translation?'译文　'+s.translation:''
      let target
      if(!i&&!j) {
        target=$('passage')
        $('original').lang=live || s.translation?'en':'zh-CN'
        $('original').textContent=p.quote
        $('translation').textContent=explain
        $('translation').hidden=!explain
      } else {
        target=line('blockquote','','snippet')
        target.append(line('p',p.quote,'locator'),line('p',explain,'explain'))
        rest.append(target)
      }
      if (p.ref) { target.dataset.ref=p.ref; target.tabIndex=-1 }
    })
  })
}
const stageLabels={understand:'梳理需求',plan:'确定检索方向',search:'检索公开经验',read:'打开原文',
  verify:'核对段落与适用性',compose:'组织方法',revise:'调整步骤与依据',check:'整理协作分工',edit:'校订应用建议'}
function tracePanel(trace,version) {
  const rounds=trace.stages.filter(s=>s[0]==='search').length
  const d=fold('查看实测过程 · '+trace.stages.length+' 个阶段 · '+trace.seconds+' 秒','trace')
  d.append(line('p',trace.started.replace('T',' ').slice(0,19)+' UTC · '+version+' · 历史记录','compact'))
  const ol=node('ol')
  let n=0
  for(const [key,t] of trace.stages) {
    const li=node('li')
    const title=key==='search' && ++n>1?'换词再查':stageLabels[key]
    li.append(node('span','+'+t+' s'),node('span',title))
    ol.append(li)
  }
  d.append(ol)
  if (rounds) {
    const info=rounds+' 轮检索，取得 '+trace.read+' 份可解析正文，排除 '+trace.rejected+' 条线索。'+
      (trace.network==='partial'?'有通道未返回结果。':'')
    d.append(line('p',info,'compact'))
    const queries=fold('检索词与通道（'+trace.searches.length+'）','queries')
    for(const item of trace.searches) {
      const p=node('p',item.query)
      p.append(node('small','第 '+item.cycle+' 轮 · '+item.channel+' · '+
        (item.status==='error'?'通道受限':item.hits+' 条线索')))
      queries.append(p)
    }
    d.append(queries)
  } else d.append(line('p','未发起联网检索。','compact'))
  return d
}
function renderWork(v) {
  const box=$('workView')
  head(box,v.trace?'实测回放 · 第 '+(v.prior.length)+' 轮':'本地匹配 · 未联网',v.job?.goal || statusHeadline(v),
       v.job?v.fit:v.reason)
  if (v.trace) {
    const d=tracePanel(v.trace,v.version)
    d.open=!v.job
    box.append(d)
  }
  if(v.job){
    const section=heading(box,v.hold?'原文复核后的拟议步骤':'接下来怎么做')
    const ol=line('ol','','schedule')
    for(const s of Demo.execution(v)){
      const li=node('li'),title=node('h3',s.title)
      title.append(node('span',s.owner))
      li.append(title,line('p',s.action))
      if(s.output) li.append(line('p','先交《'+s.output+'》','compact'))
      ol.append(li)
    }
    const stop=line('div','','callout')
    stop.append(node('strong','何时暂停'),line('p',v.job.stop))
    section.append(ol,stop)
  }
  forward(box,!v.job || v.hold?'查看暂停原因':'查看交付内容','handoff')
}
function saveOutput(pack) {
  const url=URL.createObjectURL(new Blob([JSON.stringify(pack,null,2)+'\n'],{type:'application/json;charset=utf-8'}))
  const a=node('a')
  a.download='VisionTree-'+pack.turnId+'.json'; a.href=url
  document.body.append(a); a.click(); a.remove()
  setTimeout(()=>URL.revokeObjectURL(url),3000)
}
function renderDelivery(v) {
  const box=$('handoffView'),pack=Demo.handoff(v)
  if(!pack){
    head(box,'交付暂停',statusHeadline(v),v.reason)
    box.append(line('p','本轮不生成执行指令、关系清单或交付文件。','note'))
    forward(box,'回看执行步骤','work')
    return
  }
  const c=pack.collaboration
  head(box,v.prior?'交付预览 · 第 '+v.prior.length+' 轮':'交付预览 · 本地匹配',pack.method.name,
       pack.notice+'。可在本地复制或保存，不会自动发出。')
  const toolbar=group(action('下载交付包',()=>saveOutput(pack),'filled','save'),
    action('复制 JSON',()=>copy(JSON.stringify(pack,null,2)),'secondary','copy'))
  toolbar.classList.add('deliverBtns')
  box.append(toolbar)
  const model=heading(box,'分工 2 · 方法建模')
  const parts=line('ol','','components')
  for(const s of pack.evidence){
    const row=node('li')
    const text=s.title || s.claim.split(/[。？！]/)[0]
    row.append(node('span',text))
    if(v.relations) row.append(line('small',s.where,'compact'))
    else row.append(action(s.ref,()=>moveTo(v,'method',s.ref),'cite','source'))
    parts.append(row)
  }
  model.append(parts)
  model.append(line('p',pack.modeling?'关系已加入交付包。':'默认交付方法步骤与出处。需要绘图时可添加关系。','compact'))
  const toggle=action(pack.modeling?'移除关系清单':'附上建模关系',()=>{
    v.diagram=!v.diagram
    renderDelivery(v)
    $('toggleRelations').focus({preventScroll:true})
  },'link','nodes')
  toggle.id='toggleRelations'; toggle.setAttribute('aria-pressed',String(!!pack.modeling))
  model.append(toggle)
  if (pack.modeling){
    const graph=pack.modeling
    model.append(line('p',graph.basis,'compact'))
    const names=new Map(graph.nodes.map(n=>[n.id,n.label]))
    for(const e of graph.edges){
      const row=line('div','','edge')
      row.append(names.get(e.from),node('b','→ '+e.label+' →'),names.get(e.to),
        line('div',e.refs?e.refs.join(' · '):[e.where,e.find].filter(Boolean).join(' · '),'compact'))
      model.append(row)
    }
  }
  const work=heading(box,'分工 3 · 人机协作')
  const frame=line('div','','frame'), fields=line('div','','fields')
  for (const f of c.firstOutput.fields) fields.append(node('span',f))
  frame.append(line('div','第一份成果 · 待填','label'),node('strong',c.firstOutput.name),fields)
  const prompt=line('div',c.instruction,'prompt')
  work.append(frame, group(
    action('复制协作指令',()=>copy(c.instruction),'secondary','copy'),
    action('复制表头',()=>copy(c.firstOutput.fields.map(f=>f.replace(/^[=+\-@]/,"'$&")).join('\t')),'secondary')),
    prompt)
  const data=fold('完整交付 JSON','trace')
  data.append(node('pre',JSON.stringify(pack,null,2)))
  box.append(data)
  forward(box,'回到原文与方法','method')
}
function showMatch(view, dest=panel) {
  if(current!==view){
    $('workView').replaceChildren()
    $('handoffView').replaceChildren()
  }
  current=view
  const key=view.result?.method?.id || (view.relations && view.key)
  $('continue').href='协作工具.html#'+(key || 'work')
  $('inspect').href='方法提炼.html'+(key?'#'+key:'')
  for(const b of document.querySelectorAll('#messages [data-turn]'))
    b.setAttribute('aria-pressed',String(b.dataset.turn===view.turnId))
  showPanel(dest)
}
function showPanel(dest) {
  panel=dest
  for(const b of document.querySelectorAll('[data-panel]')){
    const selected=b.dataset.panel===dest
    b.setAttribute('aria-pressed',String(selected))
    $(b.getAttribute('aria-controls')).hidden=!selected
  }
  const v=current
  if(dest==='method') renderMethod(v)
  else if(dest==='work') renderWork(v)
  else renderDelivery(v)
  const copyLabel={method:'复制方法论及出处',work:'复制执行步骤',handoff:'复制交付 JSON'}[dest]
  $('copyMethod').title=copyLabel; $('copyMethod').setAttribute('aria-label',copyLabel)
  $('copyMethod').hidden=!v.job || !!v.hold
  $('reading').scrollTop=0
}
function copyView() {
  if (panel==='method') return copy(Demo.methodText(current))
  if (panel==='work') return copy([current.job.goal, ...Demo.execution(current).map((s,i)=>
    (i+1)+'. '+s.title+' · '+s.owner+'\n'+s.action), '暂停条件　'+current.job.stop].join('\n\n'))
  const pack=Demo.handoff(current)
  if (pack) copy(JSON.stringify(pack,null,2))
}
