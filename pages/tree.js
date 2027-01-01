// Draws one decision of a model as a tree, for the Why page and the live page.
const names = ['Wizard','Knight','Cleric','Ranger']
const intro = {decide:'', aim:'Goal: ', intend:'Plan: ', muster:'Setting out: ', moment:'On the quest: ', recall:'Call off the search? ', reference:'Reference: ', invite:'To the innkeeper: ', turn:'In a chat: '}
const pad = n => String(n).padStart(2,'0')
const time = m => 'Day '+(1+Math.floor(m/1440))+' '+pad(Math.floor(m/60)%24)+':'+pad(m%60)
// The option without its details.
const short = (d, key) => (d.choices[key] || key).split(/[,.(]/)[0].trim()
function add(parent, tag, text='', cls='') {
  const e = document.createElement(tag); e.textContent = text; if (cls) e.className = cls
  parent.append(e); return e
}
// Which branch of the tree an option belongs to.
function branch(kind, key) {
  if (kind === 'turn') return /^(invite|accept|later)/.test(key) ? 'Do something together' : 'In the talk'
  if (kind !== 'decide') return 'Options'
  const who = names.find(name => key.includes('@'+name))
  return who ? 'With '+who : 'On their own'
}
// Lines between the parts of a tree. They follow when the page changes its size.
function wiring(box, core) {
  const svg = 'http://www.w3.org/2000/svg', lines = document.createElementNS(svg,'svg'), wires = []
  box.prepend(lines)
  new ResizeObserver(() => {
    const at = box.getBoundingClientRect()
    for (const [from,to,path] of wires) {
      const a = from.getBoundingClientRect(), b = to.getBoundingClientRect()
      const x1 = a.right-at.left, x2 = b.left-at.left, y1 = a.top+a.height/2-at.top, y2 = b.top+(to === core ? b.height/2 : 14)-at.top, bend = (x2-x1)*.55
      path.setAttribute('d','M'+x1+' '+y1+' C'+(x1+bend)+' '+y1+' '+(x2-bend)+' '+y2+' '+x2+' '+y2)
    }
  }).observe(box)
  return (from,to,look) => {
    const path = document.createElementNS(svg,'path')
    path.setAttribute('class',look)
    lines.append(path)
    wires.push([from,to,path])
    return path
  }
}
// What it was told on the left, what it could do on the right. The lines show what the tests find.
// live: small enough to see at once, and everything keeps its place when the answer comes.
function tree(root, d, live=false) {
  const part = add(root,'section')
  if (!live) add(part,'h2','The decision at a glance')
  const legend = live ? {} : add(part,'small')
  legend.id = 'legend'
  legend.innerHTML = '<b style="color:var(--gold)">Gold</b>: the choice, and facts its reason mentions. After a test, thick <b style="color:var(--state)">green</b> lines are facts that changed the choice, <b style="color:#ffe08a">yellow</b> ones may have. The model decides for itself; the tree only draws what it saw and what it picked.'
  const box = add(part,'div','','tree'+(live ? ' live' : '')+(d.thinking ? ' thinking' : ''))
  const left = add(box,'div'), core = add(box,'div','','core'), right = add(box,'div')
  const rows = {}, wire = wiring(box,core), leaves = {}
  Object.assign(add(core,'img'),{src:'/art/'+d.actor.toLowerCase()+'.png',alt:''})
  add(core,'strong',d.actor)
  add(core,'small',d.thinking ? 'thinking…' : time(d.minute))
  const facts = {}
  for (const [group,[look]] of Object.entries(GROUPS)) {
    const parts = d.parts.filter(p => p.group === group)
    if (!parts.length) continue
    const side = add(left,'div','',look)
    add(side,'h3',group)
    for (const p of parts) {
      const leaf = add(side,'button','','leaf'+(p.mentioned ? ' on' : ''))
      add(leaf,'b',factLabel(p))
      add(leaf,'span',factText(p.facts))
      leaf.title = factText(p.facts)
      leaf.onclick = () => rows[p.key]?.scrollIntoView({behavior:'smooth',block:'center'})
      facts[p.key] = wire(leaf,core,p.mentioned ? 'on' : '')
    }
  }
  const groups = {}
  for (const key of Object.keys(d.choices)) (groups[branch(d.kind,key)] ??= []).push(key)
  // The chosen branch, and in it the choice, come first.
  const first = d.choice && branch(d.kind,d.choice)
  const order = top => live ? undefined : (a,b) => (b === top)-(a === top)
  for (const name of Object.keys(groups).sort(order(first))) {
    const side = add(right,'div','','branch'+(name === first ? ' on' : ''))
    add(side,'h3',name)
    wire(core,side,name === first ? 'on' : '')
    for (const key of groups[name].sort(order(d.choice))) {
      const leaf = add(side,'div','','leaf'+(key === d.choice ? ' on' : ''))
      leaves[key] = add(leaf,'b','','count')
      leaf.append(Object.assign(document.createElement(key === d.choice ? 'b' : 'i'),{textContent:short(d,key)}))
      if (key === d.choice) leaf.append(' ← chosen')
      leaf.title = d.choices[key]
    }
  }
  if (d.blocked.length) {
    const side = add(right,'div','','branch')
    add(side,'h3','Not possible then')
    wire(core,side,'no')
    for (const line of d.blocked) add(side,'div',line,'leaf no')
  }
  return {rows,
    moved:(key,effect) => facts[key].setAttribute('class',{clear:'clear',maybe:'maybe'}[effect] || 'none'),
    counts:(picks,tries) => { for (const key in leaves) leaves[key].textContent = picks[key] ? picks[key]+' of '+tries : '' }}
}
