// The same header on every page.
{
 const pages={'/simulation':'Simulation','/why':'Why this choice?','/knowledge':'Knowledge','/scenarios':'Scenario Lab','/compare':'Compare','/cases':'At work','/decisions':'Decision trees'}
 const here=location.pathname==='/'?'/simulation':location.pathname
 const header=document.createElement('header'),title=document.createElement('h1'),nav=document.createElement('nav')
 title.innerHTML='<span aria-hidden="true">◆</span> Campfire'
 for(const [path,name] of Object.entries(pages)){
  const link=document.createElement('a');link.href=path;link.textContent=name
  if(path===here)link.setAttribute('aria-current','page')
  nav.append(link)
 }
 nav.setAttribute('aria-label','Pages')
 header.append(title,nav);document.currentScript.replaceWith(header)
}
