// The work results of every model. The chosen one stays in the address, so a link opens the same view.
const chosenModel = () => new URLSearchParams(location.search).get('model') || ''
const workLink = (page, name) => page+(chosenModel() ? '?model='+encodeURIComponent(chosenModel()) : '')+'#'+name
// Calls show with the chosen model and with all of them, now and whenever another one is picked.
function pickModel(parent, show) {
  return fetch('/cases/results').then(r => r.json()).then(({models}) => {
    const measured = models.filter(m => Object.keys(m.cases).length)
    if (!measured.length) return parent.append('No results yet. Run: .venv/bin/python -m lab.cases MODEL_ID')
    const label = add(parent,'label','Model '), select = add(label,'select')
    for (const m of measured) add(select,'option',m.model).value = m.id
    const open = id => {
      const model = measured.find(m => m.id === id) || measured[0]
      select.value = model.id
      history.replaceState(null,'',location.pathname+(model.id ? '?model='+encodeURIComponent(model.id) : '')+location.hash)
      show(model,models)
    }
    select.onchange = () => open(select.value)
    open(chosenModel())
  })
}
