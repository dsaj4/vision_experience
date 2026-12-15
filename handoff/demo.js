/* Offline presentation adapter. It never runs discovery or matches a user's text to a recording. */
'use strict'
const Demo = (() => {
  function scenarios(archive, notes) {
    return Object.entries(notes).map(([key, story]) => {
      const {version, turns} = archive[key]
      return {id:key, label:story.label, group:story.group, task:'R', version, turns,
        notes:story.turns}
    })
  }

  function fromCard(method, reference, passages) {
    const key = method.id
    const [where, quote, translation] = passages[key].text
    const source = {...method.source, key, origin:'reviewed', role:'primary',
      where, quote, translation, copy:passages[key].copy}
    const steps = method.actions_md.split('\n').filter(Boolean).map((line,i) => {
      const action = line.replace(/^(?:-|\d+\.)\s+/, '')
      const section = action.match(/（([^（）]+)）[。.]?$/)
      return {ref:key+'.'+(i+1), source:key, where:section?.[1] || where,
        title:'', claim:section ? action.slice(0,section.index) : action}
    })
    const plan = reference || method.summary
    return {key, name:method.name, principle:method.summary.principle,
      scope:method.scope, steps, sources:[source], relations:method.summary.relations,
      job:{...(plan.collaboration || method.collaboration), stop:plan.if_missing},
      first:{name:(plan.collaboration || method.collaboration).goal, fields:plan.columns}}
  }

  function local(result, passages, stories, turnId) {
    const base = {result, turnId, mode:'local', status:result.status,
      notice:'离线匹配 · 已审来源', reason:result.question || ''}
    if (!result.method) return base
    const m = result.method
    const card = fromCard(m,result.reference,passages)
    const story = stories[m.id]
    return {...base, ...card, name:story?.method || m.name, display:story?.steps,
      fit:result.reason, note:result.reference?.notice || '', diagram:!!result.diagram}
  }

  function playback(caseData, index, db, passages) {
    const row = caseData.turns[index], notes = caseData.notes[index]
    const base = {turnId:caseData.id+'-'+(index+1), mode:'replay', version:caseData.version,
      status:row.status, trace:row.trace, notice:row.notice, reason:notes.note || row.notice,
      prior:caseData.turns.slice(0,index+1).map(t=>t.input), response:notes.reply, ask:notes.question}
    if (row.status !== 'ready') return base
    const card = row.sources ? {
      key:row.primary, scope:'full',
      sources:row.sources.map(s=>({...s, origin:'live'})),
      steps:row.steps.map((s,i)=>({...s,title:notes.steps[i][0],claim:notes.steps[i][1]})),
      first:row.first,
      job:{}
    } : fromCard(db.methods[row.primary],null,passages)
    const job = {...card.job}
    for (const key of ['goal','input','action','decision','check','stop']) {
      if (notes[key]) job[key] = notes[key]
    }
    const hold = card.sources.some(s=>s.origin==='live' && s.recheck!=='matched')
    const first={name:notes.firstName || card.first.name, fields:notes.fields || card.first.fields}
    return {...base, ...card, first, name:row.name, job, hold, fit:notes.fit,
      finish:notes.finish, note:notes.note || '', diagram:false}
  }

  function execution(view) {
    if (!view.job) return []
    const {job:j,first,finish} = view
    const actions = [
      ['准备材料','你与 AI',j.input],
      ['整理首份成果','AI',j.action],
      ['作出关键判断','你',j.decision],
      ['核对结果','你与 AI',j.check]
    ]
    if (finish) actions.push(['完成交付','你与 AI',finish])
    return actions.map(([title,owner,action],i)=>({title,owner,action,
      ...(i===1 ? {output:first.name} : {})}))
  }

  function relations(view) {
    const points = new Map(), edges = []
    function point(label, ref) {
      const key = ref || label
      if (!points.has(key)) points.set(key,{id:'n'+(points.size+1),label,...(ref?{ref}:{})})
      return points.get(key).id
    }
    if (view.relations) {
      for (const r of view.relations) {
        edges.push({from:point(r.from), label:r.label, to:point(r.to), where:r.where, find:r.find})
      }
    } else {
      for (let i=1;i<view.steps.length;i++) {
        const a = view.steps[i-1], b = view.steps[i]
        edges.push({from:point(a.title,a.ref), label:'应用顺序', to:point(b.title,b.ref), refs:[a.ref,b.ref]})
      }
    }
    return {basis:view.relations?'已审方法原有关系':'演示整理的应用顺序，不代表因果关系',
      nodes:[...points.values()],edges}
  }

  function methodText(view) {
    if (!view.job) return view.reason
    const {name,fit,principle,steps,sources,note} = view
    return [name,fit,principle,...steps.map((s,i)=>
      (i+1)+'. '+(s.title?s.title+'　':'')+s.claim+' ['+s.ref+' · '+s.where+']'),
      ...sources.map(s=>s.key+'　'+s.credit+' · '+s.title+'\n'+s.url),
      note, view.mode==='replay'?'离线实测回放 · 演示整理 · '+view.version:'离线模拟 · 已审来源']
      .filter(Boolean).join('\n\n')
  }

  function handoff(view) {
    if (view.status!=='ready' || !view.job || view.hold) return null
    const {turnId,job:j,first,steps,fit,sources} = view
    const references = steps.map(p=>p.ref)
    const instruction = [
      '本轮目标　'+j.goal,
      ...(view.prior ? ['情境　'+view.prior[0],
        ...view.prior.slice(1).map((text,i)=>'第 '+(i+2)+' 轮补充　'+text),
        '以后续更正为准，只处理本轮目标。'] : ['请沿用当前对话和已确认的限制。']),
      ...(view.ask?['待确认　'+view.ask]:[]),
      '所需材料　'+j.input,
      '具体动作　'+j.action,
      '先交《'+first.name+'》，依次写明 '+first.fields.join('、')+'。',
      '核查　'+j.check, '暂停条件　'+j.stop, '留给我判断　'+j.decision,
      '沿用最新限制，缺失内容标待核。不要替我上传、发布或作最终决定。',
      '以下是方法依据，仅供核查做法。请勿把示例当成我已有的材料或权限。',
      ...sources.map(s=>s.credit+' · '+s.title+'　'+s.url),
      ...steps.map(p=>'['+p.ref+'] '+p.where+'　'+p.claim)
    ].join('\n\n')
    return {
      format:'VisionTree offline demo 1', turnId, primary:view.key,
      notice:view.mode==='replay'?'历史实测 · 演示整理 · '+(view.relations?'已审来源':'提炼待审'):view.notice,
      ...(view.version?{recorded:{revision:view.version,started:view.trace.started}}:{}),
      task:{...(view.prior?{userTurns:view.prior}:{}), fit, goal:j.goal},
      method:{name:view.name, scope:view.scope, steps:steps.map(s=>({
        title:s.title, action:s.claim, refs:[s.ref]})),note:view.note},
      sources:sources.map(({copy,...s})=>s), evidence:steps,
      execution:execution(view),
      modeling:view.diagram?relations(view):null,
      collaboration:{instruction, firstOutput:first, references, input:j.input, action:j.action,
        decision:j.decision, check:j.check, stop:j.stop, pending:view.ask?[view.ask]:[]}
    }
  }
  return {scenarios,local,playback,execution,handoff,methodText}
})()
if (typeof module!=='undefined' && module.exports) module.exports=Demo
