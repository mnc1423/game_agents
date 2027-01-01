// Most important first. Only match reports, never quoted speech or private thoughts.
const momentKinds = [
  ['A reference for the inn', /^The innkeeper asked \w+ about /, 'inn'],
  ['Close to death', /^\w+ is close to death\./],
  ['The raid is over', /^(Wolves|Bandits) attacked the camp and |^The raid ended\./, 'camp'],
  ['Camp is under attack', /^(Wolves|Bandits) attacked the camp!|^The camp is under attack!/, 'camp'],
  ['Someone is missing', /^\w+ (went for a walk, .*got lost .*forest\.|is lost in the deep forest\.)/, 'deep forest'],
  ['Found', /^\w+ (was found by |got back to camp alone after |was rescued by |is no longer missing\.)/],
  ['A story ends', /^The story of .* is complete/],
  ['The mine opens', /^The old mine opened/, 'old mine'],
  ['The party returns', /^[\w ,]+ (managed|failed) to .* · (coins:|no pay)/],
  ['An attack is coming', /^(Wolves|Bandits) are .* to camp\.|^Tracks lead toward camp\./, 'forest'],
  ['A betrayal', /^\w+ (was betrayed by|betrayed) \w+/],
  ['A theft', /^Theft reported\. |^\w+ (admitted to stealing from |caught a .* stolen)/],
  ['Halfway through the quest', /^Halfway through the quest: /],
  ['The party sets out', /^[\w ,]+ set out to /],
  ['A slap', /^\w+ and \w+ argued, and \w+ slapped /],
  ['A storm breaks', /^A storm broke\./, 'camp'],
  ['An apology accepted', /^\w+ apologized for .* accepted the apology$/],
  ['The festival begins', /^The festival in town has opened\./, 'town']
]

function pickMoments(notes, state, before) {
  const day = Math.floor(state.minute/1440)+1
  const clock = new Date(state.minute*60000).toISOString().slice(11,16)
  const moments = []
  function record(text, date=day, at=clock, place=null) {
    const rank = momentKinds.findIndex(([,pattern]) => pattern.test(text))
    if (rank < 0) return
    const [title,,where] = momentKinds[rank]
    const line = text.replace(/^Halfway through the quest: /,'').split(' · ')[0].split('. Not with them:')[0]
    if (/camp food|into camp|got back to camp/.test(line)) place = 'camp'
    if (line.includes('set out to ')) place = ['old road','old mine','ruins'].find(p => line.includes(p))
    if (line.includes('was found by ') && before && before.missing === line.split(' ')[0])
      place = state.characters.find(c => c.name === before.missing)?.location
    const words = line.split(/\W+/)
    const names = state.characters.map(c => c.name).filter(name => words.includes(name))
    moments.push({rank,title,line,day:date,at,names,place:where || place})
  }
  for (const note of notes) {
    const stamp = note.match(/^Day (\d+) (\d\d:\d\d) · (.*)$/)
    if (stamp) {
      const text = stamp[3]
      if (/^\w+ (to \w+ · |chose |decided )/.test(text)) continue
      record(text,Number(stamp[1]),stamp[2])
    } else if (before && /^\w+ was (betrayed|rescued) by /.test(note)) {
      const line = note.split(' · ')[0]
      const name = line.split(' ')[0]
      if (line.includes('rescued') && notes.some(n => n.includes(' · '+name+' was found by '))) continue
      record(line,day,clock,line.includes('rescued') ? state.characters.find(c => c.name === name)?.location : null)
    }
  }
  const theft = state.noticed_theft
  if (theft && theft.id !== before?.noticed_theft?.id) {
    const when = new Date(theft.minute*60000).toISOString().slice(11,16)
    const fact = theft.fact[0].toUpperCase()+theft.fact.slice(1)+'.'
    record('Theft reported. '+fact,Math.floor(theft.minute/1440)+1,when)
  }
  if (before) {
    // A long step can push an entry out of the journal.
    if (state.missing && state.missing !== before.missing && !moments.some(m => m.place === 'deep forest' && m.names.includes(state.missing)))
      record(state.missing+' is lost in the deep forest.')
    if (before.missing && !state.missing && !moments.some(m => m.title === 'Found'))
      record(before.missing+' is no longer missing.')
    if (state.attack !== before.attack && !notes.some(n => n.includes(' attacked the camp') || n.includes(' to camp. Their tracks'))) {
      if (state.attack === 'tracks') record('Tracks lead toward camp.')
      else if (state.attack) record('The camp is under attack!')
      else if (before.attack === 'raid') record('The raid ended.')
    }
    for (const person of state.characters) {
      const old = before.characters.find(c => c.name === person.name)
      if (person.health <= 15 && old?.health > 15)
        record(person.name+' is close to death. Health is '+person.health+'.',day,clock,person.location)
    }
  }
  return moments.sort((a,b) => a.rank-b.rank)
}

let highlights = [], waitingMoments = [], bannerTimer = null
function showMoment() {
  const banner = byId('moment')
  const next = waitingMoments.shift()
  banner.hidden = !next
  if (!next) {
    bannerTimer = null
    byId('report').replaceChildren()
    return
  }
  const report = byId('report')
  report.replaceChildren()
  add(report,'strong',next.title)
  add(report,'div',next.line)
  const stage = next.place && Object.keys(STAGES).find(key => STAGES[key].place === next.place)
  byId('there').hidden = !stage
  byId('there').onclick = () => look(stage)
  banner.getAnimations().forEach(animation => animation.cancel())
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches)
    banner.animate([{transform:'translateY(-105%)'},{transform:'none'}],240)
  momentCue()
  bannerTimer = setTimeout(showMoment,4000)
}

function recap(day, days) {
  const box = byId('recap')
  const openDays = [...box.querySelectorAll('details[open]')].map(el => el.dataset.day)
  box.replaceChildren()
  for (const date of [...days].sort((a,b) => b-a)) {
    let group = box
    if (date !== day) {
      group = add(box,'details','')
      group.dataset.day = date
      group.open = openDays.includes(String(date))
      add(group,'summary','Day '+date)
    }
    const best = highlights.filter(m => m.day === date).reverse()
    if (!best.length) add(group,'p','No major events.')
    for (const moment of best.sort((a,b) => a.at.localeCompare(b.at))) {
      const row = add(group,'div','')
      add(row,'time',moment.at)
      for (const name of moment.names) {
        const face = add(row,'img','')
        face.src = '/art/'+name.toLowerCase()+'.png'
        face.alt = ''
      }
      add(row,'div',moment.line)
    }
  }
}

function updateMoments(state, before) {
  if (state.backup || before && state.minute < before.minute) {
    clearTimeout(bannerTimer)
    waitingMoments = []
    showMoment()
    before = null
  }
  const notes = state.recent, known = before?.recent
  let count = notes.length
  if (before) {
    count = notes.findIndex((note,i) => note === known[0] && notes.slice(i).every((line,j) => line === known[j]))
    if (count < 0) count = notes.length
  }
  const fresh = pickMoments(notes.slice(0,count),state,before)
  const day = Math.floor(state.minute/1440)+1
  const days = new Set([day])
  for (const note of notes) {
    const stamp = note.match(/^Day (\d+) /)
    if (stamp) days.add(Number(stamp[1]))
  }
  const all = (before ? [...fresh,...highlights] : fresh)
    .filter((m,i,every) => every.findIndex(o => o.day === m.day && o.at === m.at && o.line === m.line) === i)
  highlights = [...days].flatMap(date => all.filter(m => m.day === date).sort((a,b) => a.rank-b.rank).slice(0,6))
  recap(day,days)
  if (!before || !fresh.length) return
  waitingMoments = [...waitingMoments,...fresh].sort((a,b) => a.rank-b.rank).slice(0,bannerTimer ? 2 : 3)
  if (!bannerTimer) showMoment()
}
