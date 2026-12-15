'use strict'
const $ = selector => document.querySelector(selector)
const root = $('#app'), input = $('#input'), send = $('#send'), thread = $('#thread')
const content = $('#content'), messages = $('#messages')
const views = [...document.querySelectorAll('nav button')]
const angles = { method: '通用方法', domain: '领域做法', case: '相似研究', collaboration: '协作经验' }
const leads = { skipped: '跳过', lead: '线索', read: '已读', rejected: '未采用', verified: '已定位' }
let turns = [], current = null, selected = null, view = 'method', toastTimer

function el(tag, text, cls) {
  const node = document.createElement(tag)
  if (text) node.textContent = text
  if (cls) node.className = cls
  return node
}
function symbol(id) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
  const use = document.createElementNS(svg.namespaceURI, 'use')
  use.setAttribute('href', '#' + id)
  svg.setAttribute('aria-hidden', 'true')
  svg.append(use)
  return svg
}
function button(text, click, cls) {
  const b = el('button', text, cls)
  b.type = 'button'
  b.onclick = click
  return b
}
function external(url, title) {
  if (!/^https:\/\//i.test(url)) return el('span', title)
  const a = el('a', title)
  a.href = url
  a.target = '_blank'
  a.rel = 'noopener noreferrer'
  a.append(symbol('link'))
  return a
}
function disclosure(title) {
  const box = el('details')
  box.append(el('summary', title))
  return box
}
function description(entries) {
  const dl = el('dl')
  for (let [label, text] of entries) {
    if (Array.isArray(text)) text = text.join(' · ')
    if (text) dl.append(el('dt', label), el('dd', text))
  }
  return dl
}
function taskView(task) {
  const box = disclosure('对你当前情况的理解')
  box.append(description([
    ['要完成的事', task.goal], ['进度', task.stage], ['已有', task.available], ['明确缺少', task.missing],
    ['限制与先后', task.constraints], ['暂定理解', task.assumption], ['眼下的动作', task.next],
    ['阶段成果', task.milestones], ['最终要交付', task.outcome], ['要找的做法', task.transfer]
  ]))
  return box
}
function toast(text) {
  $('#toast').textContent = text
  $('#toast').hidden = false
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => { $('#toast').hidden = true }, 2100)
}
async function copy(text) {
  try { await navigator.clipboard.writeText(text); toast('已复制') }
  catch { toast('无法访问剪贴板，请选择文字复制') }
}
function showView(name, ref) {
  view = name
  views.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.view === view)))
  content.replaceChildren()
  $('#reading').scrollTop = 0
  $('#empty').hidden = !!selected
  $('#copyView').disabled = !selected?.result
  if (!selected) return
  if (!selected.result) return renderProgress(selected)
  const r = selected.result
  if (view === 'sources') renderSources(r, ref)
  else if (view === 'agent') renderAgent(r)
  else renderMethod(r)
}
function switchTo(turn, name = 'method', mobile = false) {
  selected = turn
  for (const t of turns) t.button?.classList.toggle('active', t === turn)
  showView(name)
  if (mobile) root.classList.add('read')
}
function renderProgress(t) {
  const e = t.progress
  if (!e) return
  content.append(el('div', '本轮进度', 'caption'), el('h2', e.text))
  if (t.task) {
    content.append(el('p', t.task.next || t.task.goal))
    if (t.task.assumption) content.append(el('p', '暂定理解 · ' + t.task.assumption, 'secondary'))
    content.append(taskView(t.task))
  }
  if (t.queries?.length) {
    content.append(el('h3', '公开检索词'))
    for (const q of t.queries) content.append(el('p', angles[q.angle] + ' · ' + q.q, 'secondary'))
  }
  if (e.stage === 'read' || e.stage === 'verify') content.append(el('p', '只将能在原文定位的做法用于提炼。', 'minor'))
}
function issues(r, target) {
  const warnings = []
  for (const i of r.trace.issues) if (i.detail !== r.notice) warnings.push(i.detail)
  if (r.trace.network === 'partial') warnings.push('部分检索通道受限，可在原文依据中查看。')
  if (r.trace.network === 'error' && r.method) warnings.push('联网检索失败，本轮沿用已审库。')
  if (warnings.length) target.append(el('p', warnings.join(' '), 'warn note'))
}
function renderMethod(r) {
  const m = r.method
  if (!m) {
    const labels = { needs_context: '还差一个信息', model_unavailable: '模型暂不可用',
      network_error: '网络连接失败', evidence_gap: '还缺少可靠依据', synthesis_error: '本轮建议未通过复核' }
    content.append(el('h2', labels[r.status] || '本轮未完成'), el('p', r.notice))
    if (r.task.next) content.append(el('h3', '临时建议 · 未经原文验证'), el('p', r.task.next, 'secondary'))
    if (r.task.clear) content.append(taskView(r.task))
    issues(r, content)
    if (r.trace.searches.length) content.append(button('查看检索记录', () => showView('sources'), 'cite note'))
    renderSupplement(r)
    return
  }
  const top = el('div', r.notice, 'caption')
  top.prepend(symbol('book'))
  top.append(button('核对出处', () => showView('sources')))
  const first = r.sources.find(s => s.key === m.primary)
  const line = el('div', '主要依据 · ', 'sourceLine')
  if (first) line.append(external(first.url, first.title), el('p', first.credit || first.site, 'minor'))
  content.append(top, el('h2', m.name), el('p', m.principle), line)
  for (const extra of r.sources.filter(s => s.used && s !== first)) {
    const part = el('div', '补充依据 · ', 'sourceLine')
    part.append(external(extra.url, extra.title), el('p', extra.reason, 'minor'))
    content.append(part)
  }
  const steps = el('ol', null, 'steps')
  for (const step of m.steps) {
    const li = el('li')
    if (step.title) li.append(el('h3', step.title))
    li.append(el('p', step.action, 'secondary'))
    if (step.result) li.append(el('p', '用于你这一步 · ' + step.result, 'secondary'))
    for (const ref of step.refs) {
      const link = button('依据 ' + ref, () => showView('sources', ref), 'cite')
      link.title = r.evidence.find(p => p.ref === ref)?.claim || ''
      li.append(link)
    }
    steps.append(li)
  }
  content.append(steps, el('h3', '为什么适合现在'), el('p', m.fit, 'secondary'))
  if (first?.limit) content.append(el('p', '还需核实 · ' + first.limit, 'secondary'))
  if (m.example) content.append(el('p', m.example, 'secondary'))
  if (m.plan) content.append(el('h3', '从这里做到交付 · 本轮建议'), el('p', m.plan, 'secondary'))
  content.append(el('h3', '何时换做法'), el('p', m.switch, 'secondary'))
  const handoff = button('查看人和 AI 的分工', () => showView('agent'), 'cite note')
  handoff.append(symbol('right'))
  content.append(handoff, taskView(r.task))
  renderSupplement(r)
  issues(r, content)
}
function renderSupplement(r) {
  const local = r.supplement
  if (!local) return
  const box = disclosure('仅作局部补充 · ' + local.id + ' ' + local.name)
  box.append(el('p', local.principle), el('p', local.agent.action, 'secondary'),
    external(local.source.url, local.source.title))
  content.append(box)
}
function renderSources(r, ref) {
  const docs = r.sources
  content.append(el('div', '出处与定位 · ' + r.trace.started_at.slice(0, 10), 'caption'),
    el('h2', docs.length ? '哪些做法有原文支持' : '检索记录'))
  let active
  for (const s of docs) {
    const box = el('section', null, 'source')
    const label = (s.origin === 'reviewed' ? '已审库' : '实时提炼待审') + ' · ' + s.key + ' · ' +
      (s.key === r.method?.primary ? '主来源' : s.used ? '补充依据' : s.role === 'case' ? '领域实例，不作方法依据'
        : s.role === 'rejected' ? '复核未通过' : s.role === 'support' ? '局部参考，未采用' : '未采用')
    const heading = el('h3')
    heading.append(external(s.url, s.title))
    box.append(el('div', label, 'caption'), heading,
      el('p', [...new Set([s.credit, s.site, s.checked_on || s.read_at?.slice(0, 10)].filter(Boolean))].join(' · '), 'minor'),
      el('p', s.reason, 'secondary'))
    if (s.limit) box.append(el('p', '还需核实 · ' + s.limit, 'secondary'))
    if (s.quote) box.append(el('blockquote', s.quote), el('p', s.where, 'minor'))
    if (s.translation) box.append(el('p', s.translation, 'secondary'))
    for (const p of r.evidence.filter(p => p.source === s.key)) {
      const point = el('div', null, 'point')
      if (p.ref === ref) { active = point; point.classList.add('focus') }
      if (p.quote) point.append(el('blockquote', p.quote))
      point.append(el('p', p.ref + ' · ' + p.where + (p.kind === 'fact' ? ' · 研究或实例' :
        p.kind === 'rejected' ? ' · 未通过复核，不作依据' : p.used ? ' · 本轮采用' : ' · 未采用'), 'minor'),
        el('p', p.claim, 'secondary'))
      if (p.contribution && p.used) point.append(el('p', '补充作用 · ' + p.contribution, 'secondary'))
      box.append(point)
    }
    content.append(box)
  }
  const trail = disclosure('检索与筛选记录 · ' + r.trace.searches.length + ' 次查询')
  trail.open = !docs.length
  if (r.trace.library.reason) trail.append(el('p', '已审库 · ' + (r.trace.library.id || '') + ' ' + r.trace.library.reason, 'secondary'))
  if (r.trace.search_focus) trail.append(el('p', '检索目标 · ' + r.trace.search_focus, 'secondary'))
  if (r.trace.search_assumption) trail.append(el('p', '检索时的假设 · ' + r.trace.search_assumption, 'secondary'))
  for (const s of r.trace.searches) {
    const details = disclosure(angles[s.angle] + ' · ' + s.channel + ' · ' +
      (s.status === 'error' ? '失败 ' + s.reason : s.hits + ' 条线索'))
    details.append(el('p', s.query, 'secondary'), el('p', s.at + ' · 第 ' + s.cycle + ' 轮', 'minor'))
    if (s.sites?.length) details.append(el('p', '搜索范围 · ' + s.sites.join(' / '), 'minor'))
    for (const row of r.trace.leads.filter(x => x.channel === s.channel && x.query === s.query && x.cycle === s.cycle)) {
      const line = el('div')
      line.append(external(row.url, row.title), el('p', leads[row.status] + ' · ' + row.reason, 'minor'))
      if (row.document_url) line.append(external(row.document_url, '资料页列出的原文附件'))
      if (row.via) line.append(external(row.via, '发现此章节的页面'))
      details.append(line)
    }
    trail.append(details)
  }
  content.append(trail)
  issues(r, content)
  if (active) active.scrollIntoView({ block: 'center' })
}
function agentData(r) {
  return { notice: r.notice, task: r.task, method: r.method, agent: r.agent, sources: r.sources.filter(s => s.used),
    evidence: r.evidence.filter(p => p.used), ...(r.diagram ? {diagram:r.diagram} : {}),
    ...(r.supplement ? {supplement:r.supplement} : {}) }
}
function renderAgent(r) {
  if (!r.agent) {
    content.append(el('h2', '暂无可交接的完整方法'), el('p', r.notice))
    renderSupplement(r)
    return
  }
  const a = r.agent
  content.append(el('div', '本轮应用建议 · 由你做最终判断', 'caption'), el('h2', a.goal),
    description([['第一份成果', a.first_output?.name || r.method.first], ['需要的材料', a.input], ['AI 来做', a.action],
      ['由你决定', a.decision], ['交回内容', a.output],
      ['交回前核对', a.check], ['停在哪里', a.stop]]))
  if (a.first_output?.fields?.length) {
    const fields = a.first_output.fields
    const fmt = disclosure('第一份成果的格式')
    fmt.append(el('p', fields.join(' · '), 'secondary'), button('复制空白表头', () => {
      const line = fields.map(f => f.replace(/^[=+\-@]/, "'$&")).join('\t')
      copy(line)
    }, 'cite'))
    content.append(fmt)
  }
  content.append(el('h3', '方法依据'))
  for (const ref of a.references) content.append(button(ref, () => showView('sources', ref), 'cite'))
  if (r.diagram) {
    content.append(el('h3', '按请求提供的关系'))
    for (const e of r.diagram) content.append(el('p', [e.from, e.label, e.to].join(' → '), 'secondary'))
  }
  renderSupplement(r)
  const b = button('复制协作 JSON', () => copy(JSON.stringify(agentData(r), null, 2)), 'cite note')
  b.prepend(symbol('copy'))
  content.append(el('div', null, 'divider'), b, el('p', '包含步骤、分工、停止条件与可核对的引用。', 'minor'))
}
function answer(turn, r) {
  turn.result = r
  const box = turn.box
  box.replaceChildren()
  const title = r.method ? r.notice + ' · ' + r.sources.filter(s => s.used).length + ' 篇依据'
    : r.status === 'needs_context' ? '确认目标' : '查看本轮记录'
  turn.button = button(title, () => switchTo(turn, 'method', true), 'match')
  turn.button.prepend(symbol('book'))
  turn.button.append(symbol('right'))
  box.append(turn.button)
  if (r.method) {
    box.append(el('h3', r.method.name))
    box.append(el('p', r.method.fit))
    if (r.task.assumption) box.append(el('p', '暂定理解 · ' + r.task.assumption, 'secondary'))
    box.append(el('p', r.method.first, 'first'))
    if (r.method.plan) box.append(el('p', r.method.plan))
    if (r.task.question) box.append(el('p', r.task.question))
    else if (r.agent?.decision) box.append(el('p', '留给你判断 · ' + r.agent.decision, 'secondary'))
  } else {
    box.append(el('p', r.notice))
    if (r.task.next) box.append(el('p', '临时建议（无来源）· ' + r.task.next, 'secondary'))
  }
  issues(r, box)
  if (selected === turn) switchTo(turn)
}
function updateSend() {
  send.disabled = !current && !input.value.trim()
  send.setAttribute('aria-label', current ? '停止本轮' : '发送')
  send.replaceChildren(symbol(current ? 'stop' : 'arrow'))
}
function tick(turn) {
  turn.line.textContent = (turn.progress?.text || '正在连接本机服务') + ' · ' +
    Math.floor((Date.now() - turn.start) / 1000) + ' 秒'
}
async function readStream(response, turn) {
  if (!response.ok) throw Error((await response.json()).error || '请求失败')
  let buffer = ''
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += value
    const lines = buffer.split('\n')
    buffer = lines.pop()
    for (const line of lines) {
      if (!line || current !== turn) continue
      const event = JSON.parse(line)
      if (event.type === 'error') throw Error(event.error)
      if (event.type === 'result') { answer(turn, event.data); return }
      turn.progress = event
      if (event.task) turn.task = event.task
      if (event.queries) turn.queries = event.queries
      tick(turn)
      if (selected === turn) showView(view)
    }
  }
  if (!turn.result) throw Error('连接中断，本轮没有取得完整结果。')
}
async function submit() {
  if (current) { current.controller.abort(); return }
  const context = input.value.trim()
  if (!context) return
  const history = turns.filter(t => t.result).slice(-8).map(t => t.text)
  const turn = { text: context, box: el('div', null, 'message assistant'), start: Date.now(),
    controller: new AbortController(), line: el('span') }
  const pending = el('div', null, 'pending')
  pending.append(el('span', null, 'dot'), turn.line)
  turn.box.append(pending)
  turns.push(turn)
  current = turn
  tick(turn)
  const timer = setInterval(() => tick(turn), 1000)
  $('#welcome').hidden = true
  messages.append(el('div', context, 'message user'), turn.box)
  input.value = ''
  updateSend()
  switchTo(turn)
  thread.scrollTop = thread.scrollHeight
  try {
    const body = {context}
    if (history.length) body.history = history
    if ($('#supplement').checked) body.include_supplements = true
    const response = await fetch('/api/discover', {method: 'POST', signal: turn.controller.signal,
      headers: {'Content-Type':'application/json', 'Accept':'application/x-ndjson'}, body: JSON.stringify(body)})
    await readStream(response, turn)
  } catch (err) {
    const text = err.name === 'AbortError' ? '已停止本轮。' :
      (err.name === 'TypeError' ? '连接中断，请检查本机服务。' : err.message)
    turn.box.replaceChildren(el('p', text, 'secondary'), button('重新填入', () => {
      input.value = context; updateSend(); input.focus()
    }, 'cite'))
    if (selected === turn) switchTo(null)
  } finally {
    clearInterval(timer)
    if (current === turn) {
      current = null
      updateSend()
      thread.scrollTop = thread.scrollHeight
      if (!root.classList.contains('read')) input.focus()
    }
  }
}
$('#compose').onsubmit = e => { e.preventDefault(); submit() }
input.oninput = updateSend
input.onkeydown = e => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    if (!current) submit()
  }
}
$('#reset').onclick = () => {
  current?.controller.abort()
  current = null
  turns = []
  messages.replaceChildren()
  input.value = ''
  $('#supplement').checked = false
  $('#welcome').hidden = false
  root.classList.remove('read')
  switchTo(null)
  updateSend()
  input.focus()
}
$('#settings').onclick = () => $('#privacy').showModal()
$('#show').onclick = () => root.classList.add('read')
$('#backToChat').onclick = () => root.classList.remove('read')
views.forEach(btn => { btn.onclick = () => showView(btn.dataset.view) })
$('#copyView').onclick = () => {
  const r = selected.result
  if (view === 'agent' && r.agent) return copy(JSON.stringify(agentData(r), null, 2))
  const links = r.sources.filter(s => view === 'sources' || s.used).map(s => [s.key, s.title, s.url].join(' · '))
  copy([content.innerText, ...links].join('\n\n'))
}
fetch('/api/status').then(r => r.json()).then(s => {
  $('#mode').textContent = s.offline ? '仅本地匹配' : !s.configured ? '模型未配置' : s.library ? '联网发现' : '联网 · 空库'
}).catch(() => toast('本机服务未连接'))
