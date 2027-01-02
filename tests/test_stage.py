"""Runs the drawing code of the simulation page in Chrome without a window. Skipped where Chrome is missing."""
import base64
import json
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import dashboard
import world

WINDOWS = Path("/mnt/c/Program Files/Google/Chrome/Application/chrome.exe")
CHROME = next((path for name in ("google-chrome", "chromium", "chromium-browser", "chrome") if (path := shutil.which(name))),
              str(WINDOWS) if WINDOWS.is_file() and shutil.which("cmd.exe") else None)

# One page with every case takes more than a minute on a slow computer.
PAGES = 4

PAGE = """<!DOCTYPE html><canvas width=1800 height=1452></canvas><pre id=result>nothing</pre>
<script src=/words.js></script><script src=/scene.js></script><script src=/effects.js></script><script src=/spells.js></script>
<script src=/moments.js></script><script src=/places.js></script><script src=/stage.js></script>
<script>
// The tests move the time forward themselves.
let clock=1000;performance.now=()=>clock;window.requestAnimationFrame=()=>0
const ctx=document.querySelector('canvas').getContext('2d'),found={}
const person=(name,more={})=>({name,location:'camp',health:100,illness:0,activity:{kind:'rest'},...more})
const state=(changes={})=>({minute:600,dark:false,festival:null,attack:null,quest:null,weather:null,traveler:null,
 characters:['Wizard','Knight','Cleric','Ranger'].map(n=>person(n,changes[n]))})
// Paint until everyone has arrived, or for two minutes.
const walk=()=>{let n=0;do{clock+=45;paintStage(clock)}while(++n<2700&&Object.values(campers).some(o=>o.way.length));return n}
const start=changes=>{campers={};painter=null;changeStage('camp',state(changes));showState(ctx,state(changes))}
const away=(a,b)=>Math.hypot(campers[a].at[0]-campers[b].at[0],campers[a].at[1]-campers[b].at[1])
const CASES={
 moments(){
  const before=state(),after=state({Knight:{health:12}})
  const notes=['Day 2 00:20 · The festival in town has opened.',
   'Day 2 00:15 · Wizard to Knight · "Wolves attacked the camp!"',
   'Day 2 00:10 · Wolves attacked the camp and were driven off. Hurt: Ranger.',
   'Day 2 00:05 · Wolves attacked the camp!',
   'Day 1 23:50 · Wizard and Ranger failed to patrol the old road · no pay',
   'Day 1 23:00 · A storm broke. The forest and the training ground are closed.']
  after.minute=1460
  return pickMoments(notes,after,before).map(m=>[m.day,m.at,m.names,m.place])
 },
 moreMoments(){
  const reports = ['Wolves are on their way to camp. Their tracks are in the forest.',
   'Wizard and Knight set out to patrol the old road', 'Ranger went for a walk, fell and got lost deep in the forest.',
   'Ranger was found by Knight', 'Knight and Wizard argued, and Wizard slapped Knight.',
   'Wizard apologized for slapping Knight and Knight accepted the apology',
   'Halfway through the quest: The floor of the hall gives way under Cleric.',
   'Wizard and Knight managed to patrol the old road · coins: Wizard 15, Knight 15']
  const before=state(),after=state({Ranger:{health:15,location:'inn'}})
  after.noticed_theft={id:'a',minute:600,fact:'one coin was stolen from Knight'}
  const notes=reports.map(text=>'Day 1 10:00 · '+text)
  notes.push('Knight was betrayed by Ranger · trust -30')
  return [pickMoments(notes,after,before).length,pickMoments([],after,after).length]
 },
 cameraView(){
  const ctx=document.createElement('canvas').getContext('2d')
  const saved={camp:STAGES.camp,selected,clock,painter,latest,view,campers,lens,drag,ground,floor,walkable,hills,stageName,STAGE,HEARTH,roomOf,foes,foesOn}
  STAGES.camp={...STAGES.camp,view:[200,160]}
  try{
   painter=null;changeStage('camp',state());showState(ctx,state());selected='Wizard'
   const draw=()=>{clock+=50;paintStage(clock);return [cameraOf().left,cameraOf().top]}
   const first=draw(),target=onStage(campers.wizard.at).map((v,i)=>Math.round(v-[100,80][i]))
   selected='Knight'
   const step=draw()
   for(let i=0;i<60;i++)draw()
   const end=draw(),steady=draw()
   ctx.canvas.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowLeft'}))
   const key=draw()
   pan(999,-100);const edge=draw()
   ctx.canvas.dispatchEvent(new MouseEvent('dblclick'))
   const back=draw()
   selected='World';cameraOf().time=null
   const group=draw(),mean=[0,1].map(i=>Math.round(Object.values(campers).reduce((n,o)=>n+onStage(o.at)[i]/4,0)-[100,80][i]))
   campers={};cameraOf().time=null
   return {first,target,step,end,steady,key,edge,back,group,mean,empty:draw()}
  }finally{
   STAGES.camp=saved.camp
   ;({selected,clock,painter,latest,view,campers,lens,drag,ground,floor,walkable,hills,stageName,STAGE,HEARTH,roomOf,foes,foesOn}=saved)
  }
 },
 without(){
  const stands=name=>PARTY.map(who=>{stageName=name;STAGE=STAGES[name];return placeFor(who,person(who,{activity:{kind:'rest'}})).stands})
  try{return {river:stands('river'),library:stands('library')}}finally{stageName='camp';STAGE=STAGES.camp}
 },
 facing(){
  // Clockwise from the viewer: S SE E NE N NW W SW.
  return [[1,1],[1,0],[1,-1],[0,-1],[-1,-1],[-1,0],[-1,1],[0,1]].map(to=>facing([0,0],to))
 },
 walking(){
  start();const one=campers.knight,[x,y]=one.at;one.way=[[x-9,y-9]];one.from=one.left=null
  clock+=45;paintStage(clock);clock+=45;paintStage(clock);return {row:one.row,walks:one.walks}
 },
 leaving(){
  start();showState(ctx,state({Cleric:{location:'forest'}}))
  clock+=45;paintStage(clock);const during='cleric' in campers
  walk();return {during,after:'cleric' in campers,others:Object.keys(campers).sort()}
 },
 coming(){
  start({Ranger:{location:'forest'}});const before='ranger' in campers
  showState(ctx,state());const door=campers.ranger.at.join()===STAGE.entry[0].join()
  walk();return {before,door,arrived:campers.ranger.at.join()===placeFor('ranger',person('Ranger')).at.join()}
 },
 talking(){
  const idle={activity:null},far={activity:{kind:'train'}};start({Wizard:idle,Knight:far});const before=away('wizard','knight')
  showState(ctx,state({Wizard:{...idle,chatting:'Knight'},Knight:{...far,chatting:'Wizard'}}))
  walk();const during=away('wizard','knight'),mates=[campers.wizard.mate,campers.knight.mate]
  showState(ctx,state({Wizard:{activity:{kind:'rest'}},Knight:far}));clock+=CHAT+1000;paintStage(clock);walk()
  return {before,during,mates,after:away('wizard','knight')}
 },
 hiding(){
  const scared={Cleric:{activity:{kind:'hide behind',target:'Knight'}}};start(scared)
  showState(ctx,{...state(scared),attack:'raid',foe:'bandits'});walk()
  const far=n=>Math.hypot(campers[n].at[0]-RAIDED[0][0],campers[n].at[1]-RAIDED[0][1])
  const [a,b]=['cleric','knight'].map(n=>onStage(campers[n].at)[0])
  return {near:away('cleric','knight'),behind:far('cleric')-far('knight'),beside:Math.abs(a-b)}
 },
 arriving(){
  // Everyone comes back to camp at the same moment.
  const gone=Object.fromEntries(['Wizard','Knight','Cleric','Ranger'].map(n=>[n,{location:'forest'}]));start(gone);showState(ctx,state())
  let near=1e9,n=0
  do{clock+=45;paintStage(clock);const out=Object.values(campers).filter(o=>o.walks&&o.wait<=clock).map(o=>onStage(o.at));out.forEach((p,i)=>out.slice(i+1).forEach(q=>near=Math.min(near,Math.hypot(p[0]-q[0],p[1]-q[1]))))}while(++n<2700&&Object.values(campers).some(o=>o.way.length))
  return {near,there:Object.values(campers).every(o=>!o.way.length)}
 },
 passing(){
  // Two swap places head on, two cross, and one has to get past someone who stands in the middle.
  const run=ways=>{
   start(Object.fromEntries(['Wizard','Knight','Cleric','Ranger'].map(n=>[n,{activity:{kind:'train'},...n.toLowerCase() in ways?{}:{location:'forest'}}])))
   for(const [n,[a,b]] of Object.entries(ways))Object.assign(campers[n],{at:a,way:b?route(a,b):[],from:null,left:null})
   let near=1e9,n=0;const all=Object.values(campers)
   do{clock+=45;paintStage(clock);all.forEach((p,i)=>all.slice(i+1).forEach(q=>near=Math.min(near,apart(p.at,q.at))))}while(++n<900&&all.some(o=>o.way.length))
   return {near,seconds:n*.045,there:Object.entries(ways).every(([n,[a,b]])=>apart(campers[n].at,b||a)<.1)}
  }
  return {swap:run({knight:[[164,138],[164,168]],cleric:[[164,168],[164,138]]}),cross:run({wizard:[[164,142],[164,168]],ranger:[[152,156],[178,152]]}),
   around:run({knight:[[164,138],[164,168]],cleric:[[164,153]]}),three:run({knight:[[164,138],[164,168]],cleric:[[164,168],[164,138]],ranger:[[164,153]]})}
 },
 solid(){
  // Every way between two places where people stroll, dot by dot.
  start();const hit=[],spots=STAGE.strolls.map(p=>p.slice(0,2))
  for(const a of spots)for(const b of spots){let from=a;for(const to of route(a,b)){for(let t=0;t<=1;t+=.02){const x=from[0]+(to[0]-from[0])*t,y=from[1]+(to[1]-from[1])*t;if(!floor.free(Math.floor(x),Math.floor(y)))hit.push([Math.round(x),Math.round(y)].join())}from=to}}
  return [...new Set(hit)]
 },
 poses(){
  // Row 1 faces the lower right, row 3 the upper right.
  start();return {sleep:poseFor('sleep',1),train:poseFor('train',1),behind:poseFor('train',3),rest:poseFor('rest',1),fire:poseFor('rest',3),
   eat:poseFor('eat',1,true),chew:poseFor('eat',1,false),across:poseFor('eat',3,true),study:poseFor('study',1),hide:poseFor('hide behind',1),idle:poseFor(undefined,1)??null,
   drawn:Object.values(POSED).every(p=>p==='fight'||POSE[p])}
 },
 spells(){
  // The Knight trains for a while, then rests. The Wizard is cared for.
  const cared={Wizard:{activity:{kind:'tended'}},Knight:{activity:{kind:'train'}}},seen=new Set();start(cared)
  const look=()=>PARTY.forEach(n=>campers[n].spell&&seen.add(n+' '+campers[n].spell.name))
  for(let i=0;i<120;i++){clock+=45;paintStage(clock);look()}
  showState(ctx,state());walk();for(let i=0;i<5;i++){clock+=45;paintStage(clock)}
  return {seen:[...seen].sort(),after:PARTY.filter(n=>campers[n].spell)}
 },
 glow(){
  // Everyone drinks a potion, two of them facing left. The light always lies on the drawing they have at that moment.
  start(Object.fromEntries(['Wizard','Knight','Cleric','Ranger'].map(n=>[n,{activity:{kind:'drink potion'}}])));walk()
  const own=actorOf,given={};let lit=0,turned=0
  for(let i=0;i<90;i++){clock+=45;const drawn=[];actorOf=(...a)=>{drawn.push(a[0]);return own(...a)};paintStage(clock)
   PARTY.map(n=>campers[n]).forEach(o=>{const s=o.spell;if(!s)return;lit++;turned+=s.flip||!drawn.some(d=>{const a=own(d,0);return a.pixels.length===s.actor.pixels.length&&a.pixels.every((c,k)=>c===s.actor.pixels[k])})})}
  actorOf=own;return {lit:lit>20,turned}
 },
 shots(){
  // How many arrows fly in three rounds, whether each leaves near the bow, and where the last one lands.
  const own=paintArrow,count=(stage,place,more)=>{
   const s={...state(Object.fromEntries(PARTY.map(n=>[n[0].toUpperCase()+n.slice(1),{location:place,activity:{kind:more.kind}}]))),...more}
   campers={};painter=null;changeStage(stage,s);showState(ctx,s);for(let i=0;i<200;i++){clock+=45;paintStage(clock)}
   const flown=new Set();let last=null,bow=0;paintArrow=(c,from,to,...rest)=>{flown.add(from.join()+Math.floor((clock+campers.ranger.slot*700-SHOT.at)/SHOT.round));last=to;const [x,y]=onStage(campers.ranger.at);bow=Math.max(bow,Math.hypot(from[0]-x,from[1]-y+29));own(c,from,to,...rest)}
   for(let i=0;i<280;i++){clock+=15;paintStage(clock)}
   return {flown:flown.size,bow,last}
  }
  try{
   const train=count('training','training ground',{kind:'train'}),[x,y]=onStage(campers.ranger.look)
   return {train:train.flown,bow:train.bow,miss:Math.hypot(train.last[0]-x,train.last[1]-y+30),raid:count('camp','camp',{kind:'defend',attack:'raid',foe:'wolves'}).flown,
    rest:count('camp','camp',{kind:'rest'}).flown}
  }finally{paintArrow=own;campers={};painter=null;changeStage('camp',state());showState(ctx,state())}
 },
 dashes(){
  // Fighters change their place around their post and never leave the floor. Whoever walks in a raid is faster than in peace.
  const fights={...state(Object.fromEntries(['Wizard','Knight','Cleric','Ranger'].map(n=>[n,{activity:{kind:'defend'}}]))),attack:'raid',foe:'wolves'}
  campers={};painter=null;changeStage('camp',fights);showState(ctx,fights);clock+=45;paintStage(clock)
  const post=Object.fromEntries(PARTY.map(n=>[n,campers[n].at])),far={},off=new Set();let near=1e9,pace=0
  for(let i=0;i<1800;i++){clock+=30;paintStage(clock);PARTY.forEach((n,k)=>{const o=campers[n];far[n]=Math.max(far[n]||0,apart(o.at,post[n]));if(!floor.free(...o.at))off.add(n);if(o.walks)pace=o.pace;PARTY.slice(k+1).forEach(m=>near=Math.min(near,apart(o.at,campers[m].at)))})}
  start();showState(ctx,state({Knight:{activity:{kind:'work'}}}));clock+=45;paintStage(clock);const calm=campers.knight.pace
  return {moved:Object.values(far).filter(f=>f>8).length,farthest:Math.max(...Object.values(far)),off:off.size,near,pace,calm}
 },
 rolls(){
  // Fighters roll through all six drawings on the floor, never away from the viewer, and not while badly hurt.
  const own=cutOut,steps={},ways=new Set(),run=(health,turns)=>{
   const fights={...state(Object.fromEntries(['Wizard','Knight','Cleric','Ranger'].map(n=>[n,{health,activity:{kind:'defend'}}]))),attack:'raid',foe:'wolves'}
   campers={};painter=null;changeStage('camp',fights);showState(ctx,fights)
   for(let i=0;i<turns;i++){clock+=40;paintStage(clock);PARTY.forEach(n=>{if(campers[n].rolls&&campers[n].walks)ways.add(campers[n].row)})}
  }
  try{cutOut=(part,row,column,...rest)=>{if(part.endsWith('-roll'))(steps[part.slice(0,-5)]??=new Set()).add(column);return own(part,row,column,...rest)}
   run(WEAK,900);const hurt=Object.keys(steps).length;run(90,2500)
   return {hurt,who:Object.keys(steps).sort(),drawings:Math.min(...Object.values(steps).map(s=>s.size)),away:[3,4,5].filter(w=>ways.has(w)).length}
  }finally{cutOut=own;start();showState(ctx,state());clock+=45;paintStage(clock)}
 },
 raid(){
  // They run in from the path, spread out, and turn to whoever is nearest. Later they are gone.
  start();const calm=foes.length;showState(ctx,{...state(),attack:'raid',foe:'wolves'})
  clock+=45;paintStage(clock);const first=foes.map(f=>f.at[0]);let near=1e9,off=0;const rows=new Set()
  for(let i=0;i<700;i++){clock+=45;paintStage(clock);foes.forEach((f,k)=>{if(f.runs)rows.add(f.row);if(i>150){if(!floor.free(...f.at))off++;foes.slice(k+1).forEach(g=>near=Math.min(near,apart(f.at,g.at)))}})}
  const there=foes.length;showState(ctx,state());clock+=45;paintStage(clock);return {calm,first:Math.min(...first),near,off,ways:rows.size,there,after:foes.length}
 },
 bedtime(){
  // To bed step by step, up again the other way round, and already asleep for whoever opens the page at night.
  const asleep=Object.fromEntries(['Wizard','Knight','Cleric','Ranger'].map(n=>[n,{activity:{kind:'sleep'}}])),one=()=>campers.knight
  const seen=(n,changes)=>{showState(ctx,state(changes));const steps=[];for(let i=0;i<n;i++){clock+=45;paintStage(clock);const s=one().bed==null?-1:bedStep(one(),clock);if(steps.at(-1)!==s)steps.push(s)}return steps}
  start();const down=seen(500,asleep),up=seen(500),stands=one().bed==null
  start(asleep);return {down,up,stands,first:bedStep(one(),clock)}
 },
 moves(){
  // What happens to them, drawing by drawing, and that they go on afterwards.
  const all=(more,extra)=>({...state(Object.fromEntries(['Wizard','Knight','Cleric','Ranger'].map(n=>[n,more]))),...extra})
  const seen=(before,after)=>{
   campers={};painter=null;changeStage('camp',before);showState(ctx,before);clock+=45;paintStage(clock);showState(ctx,after);const steps=[];let high=0
   for(let i=0;i<200;i++){clock+=45;paintStage(clock);const one=campers.knight,a=one.act?acting(one,clock):null,s=a?a.drawing.join(''):'';high=Math.max(high,a?.hop||0);if(steps.at(-1)!==s)steps.push(s)}
   return {steps,high,over:!campers.knight.act}
  }
  const idle={activity:null},hurt=health=>({...idle,health})
  return {ready:PARTY.every(n=>STAGE_ART[n+'-moves']),stagger:seen(all(hurt(90)),all(hurt(70))),collapse:seen(all(hurt(40)),all(hurt(20))),scratch:seen(all(hurt(90)),all(hurt(85))),
   asleep:seen(all({health:40,activity:{kind:'sleep'}}),all({health:20,activity:{kind:'sleep'}})),
   won:seen(all(idle,{attack:'raid',foe:'wolves'}),all(idle,{driven_off:700})),later:seen(all(idle,{driven_off:700}),all(idle,{driven_off:700}))}
 },
 light(){
  // At the fire it is brighter and warmer than at the edge of the camp, and shadows point away from the flames.
  start();const day=lightAt([122,142]);showState(ctx,{...state(),dark:true})
  const [fire,edge]=[lightAt([126,144]),lightAt([72,188])],[{to}]=shadowsOf([126,144])
  return {day,fire,edge,to}
 },
 reach(){
  // Everyone can walk from the door to every place, around whatever stands there.
  const bad=[]
  for(const [name,stage] of Object.entries(STAGES)){
   if(name==='guestroom')continue
   campers={};painter=null;const s={...state(),characters:[]};changeStage(name,s);if(!floor){bad.push(name+' has no floor');continue}
   for(const [group,spots] of Object.entries(stage.spots))for(const spot of spots){const goal=spot.up?.[0]||spot;let from=stage.entry[0]
    for(const to of route(from,goal)){for(let t=0;t<=1;t+=.02){const x=from[0]+(to[0]-from[0])*t,y=from[1]+(to[1]-from[1])*t;if(Math.hypot(x-goal[0],y-goal[1])>12&&Math.hypot(x-stage.entry[0][0],y-stage.entry[0][1])>5&&!floor.free(Math.floor(x),Math.floor(y))){bad.push(name+' '+group+' '+goal);t=2}}from=to}}
  }
  start();return [...new Set(bad)]
 },
 hill(){
  // Up the steps to the lookout: on the hill by the end, and never a jump on the way.
  start();const one=campers.knight;Object.assign(one,{at:[150,140],way:route([150,140],[75,48]),from:null,left:null})
  const ground=[];let n=0
  while(one.way.length&&++n<2700){clock+=45;along(one,clock);ground.push(rise(...one.at))}
  return {foot:ground[0],top:ground.at(-1),jump:Math.max(...ground.slice(1).map((h,i)=>Math.abs(h-ground[i])))}
 },
 bubbles(){
  const idle={activity:null},talk=n=>({...idle,chatting:n}),all={Wizard:talk('Knight'),Knight:talk('Wizard'),Cleric:talk('Ranger'),Ranger:talk('Cleric')}
  start({Wizard:idle,Knight:idle,Cleric:idle,Ranger:idle});showState(ctx,state(all));walk()
  const on=[];for(const n of PARTY){const [x,y]=onStage(campers[n].at),[i,j]=bubbleFor(campers[n],x,y,56);for(const o of PARTY)if(o!==n){const [a,b]=onStage(campers[o].at);if(x+i+9>a-12&&x+i<a+12&&y-56+j+7>b-50&&y-56+j<b)on.push(n+' on '+o)}}
  return on
 },
 seats(){
  start();const seats=PARTY.map(n=>[...campers[n].at,campers[n].seat])
  start(Object.fromEntries(['Wizard','Knight','Cleric','Ranger'].map(n=>[n,{activity:null}])))
  return {seats,standing:PARTY.map(n=>campers[n].seat)}
 },
 apart(){
  // The two nearest places of every group that several can use at once, in dots on the screen.
  const near={};for(const [name,stage] of Object.entries(STAGES))for(const [group,spots] of Object.entries(stage.spots||{})){
   const at=spots.filter(Array.isArray).map(onStage);if(at.length)near[name+' '+group]=Math.min(...at.flatMap((p,i)=>at.slice(i+1).map(q=>Math.hypot(p[0]-q[0],p[1]-q[1]))))
  }
  return near
 }
}
addEventListener('load',async()=>{
 await spellsReady
 // Each of several pages runs its share of the cases.
 const [share,pages]=location.search.slice(1).split('/').map(Number)
 for(const [name,run] of Object.entries(CASES).filter((_,i)=>i%pages===share))try{found[name]=run()}catch(e){found[name]={error:e.stack}}
 result.textContent='RESULT'+btoa(JSON.stringify(found))+'END'
})
</script>"""


NARROW = """<!DOCTYPE html><iframe width="320" height="740" src="/simulation"></iframe>
<script>
const frame = document.querySelector('iframe')
function check(){
 const page = frame.contentWindow, doc = frame.contentDocument
 if(!doc.querySelector('#party article')) return setTimeout(check,50)
 const notes = ['Day 2 00:15 · A storm broke.', 'Day 2 00:10 · Wolves attacked the camp!',
                'Day 2 00:05 · The festival in town has opened.', 'Day 1 23:59 · Wolves attacked the camp!']
 const before = {minute:1440,journal:[],recent:[],characters:[]}, after = {...before,minute:1460,journal:notes.slice(0,1),recent:notes}
 page.updateMoments(before,null)
 page.updateMoments(after,before)
 page.updateMoments(after,after)
 const sound = doc.querySelector('#sound')
 const silent = page.eval('audio === undefined')
 sound.click()
 page.setPlaying(true)
 page.momentCue()
 const enabled = sound.getAttribute('aria-pressed') === 'true' && page.eval('!!mix')
 page.setPlaying(false)
 sound.click()
 const muted = sound.getAttribute('aria-pressed') === 'false' && !page.soundOn()
 const banner = doc.querySelector('#moment'), canvas = doc.querySelector('canvas')
 const fits = banner.clientWidth >= banner.scrollWidth && banner.getBoundingClientRect().bottom <= canvas.getBoundingClientRect().bottom
 const times = [...doc.querySelectorAll('#recap time')].map(el=>el.textContent)
 const result = [fits && silent && enabled && muted,doc.querySelector('#report strong').textContent,doc.querySelectorAll('#recap details:not([open])').length,times]
 document.body.append('CHECK'+JSON.stringify(result)+'END')
}
check()
</script>"""


INVITE = """<!DOCTYPE html><iframe width="320" height="740" src="/simulation"></iframe>
<script>
const frame = document.querySelector('iframe')
async function check(){
 const page = frame.contentWindow, doc = frame.contentDocument
 if(!doc.querySelector('#party article')) return setTimeout(check,50)
 page.open('World')
 doc.querySelector('#auto').checked = false
 doc.querySelector('#quest').click()
 await page.eval('turn')
 const box = doc.querySelector('#invitation')
 for (const input of [...box.querySelectorAll('input:enabled')].slice(0,2)) input.click()
 doc.querySelector('#mind').value = ''
 box.querySelector('select').value = 20
 box.querySelector('#invite').click()
 await page.eval('turn')
 const fits = doc.documentElement.scrollWidth <= 320 && box.scrollWidth <= box.clientWidth
 const answers = box.querySelectorAll('.choice')
 doc.querySelector('#mind').value = ''
 answers[0].querySelector('button').click()
 document.body.append('INVITE'+JSON.stringify([fits,answers.length,doc.querySelector('#question').value])+'END')
}
check()
</script>"""


class Handler(dashboard.Handler):
    def do_GET(self):
        if self.path == "/invite":
            return self.reply(INVITE.encode())
        if self.path == "/narrow":
            return self.reply(NARROW.encode())
        return self.reply(PAGE.encode()) if self.path.startswith("/test?") else super().do_GET()

    def log_message(self, *_):
        pass


def profile_folder():
    """Windows Chrome needs its folder on a Windows drive."""
    if CHROME != str(WINDOWS):
        return None
    temp = subprocess.run(["cmd.exe", "/c", "echo %TEMP%"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
    return subprocess.run(["wslpath", temp], capture_output=True, text=True).stdout.strip()


def windows(path):
    return subprocess.run(["wslpath", "-w", path], capture_output=True, text=True).stdout.strip() if CHROME == str(WINDOWS) else path


def load(path):
    """What Chrome makes of a page"""
    server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    # Chrome closes connections without waiting when it is done.
    server.handle_error = lambda *_: None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        page, tries = "", 0
        # Windows may take a moment to see a new port in WSL. Chrome then finds nobody there and prints nothing.
        while not page and tries < 5:
            tries += 1
            with tempfile.TemporaryDirectory(dir=profile_folder(), ignore_cleanup_errors=True) as folder:
                page = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir="+windows(folder),
                                       "--virtual-time-budget=20000", "--dump-dom", f"http://127.0.0.1:{server.server_port}{path}"],
                                      capture_output=True, text=True, errors="replace", timeout=120).stdout
    finally:
        server.shutdown()
        server.server_close()
    return page


@unittest.skipUnless(CHROME, "needs Chrome")
class SimulationPage(unittest.TestCase):
    def test_invite_at_320(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(world, "DB", Path(folder) / "save.db"):
            world.init(world.DB)
            page = load("/invite")
        self.assertIn('INVITE[true,2,"Why did you answer the innkeeper like that?"]END', page[-1500:])

    def test_narrow_highlights(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(world, "DB", Path(folder) / "save.db"):
            world.init(world.DB)
            page = load("/narrow")
        self.assertIn('CHECK[true,"Camp is under attack",1,["00:05","00:10","00:15","23:59"]]END', page[-1500:])


    def test_shows_everyone_and_the_camera(self):
        # The page and the drawing code share their names, so a clash leaves the page empty.
        with tempfile.TemporaryDirectory() as folder, patch.object(world, "DB", Path(folder) / "save.db"):
            world.init(world.DB)
            page = load("/simulation")
        for name in ("Wizard", "Knight", "Cleric", "Ranger"):
            self.assertIn(f'id="card-{name}"', page)
        self.assertRegex(page, r"<canvas[^>]*data-pan")


@unittest.skipUnless(CHROME, "needs Chrome")
class Stage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.found = {}
        with ThreadPoolExecutor(PAGES) as pool:
            for page in pool.map(load, [f"/test?{i}/{PAGES}" for i in range(PAGES)]):
                found = re.search("RESULT(.*?)END", page)
                if not found:
                    raise AssertionError("The page did not finish: " + page[-500:])
                cls.found |= json.loads(base64.b64decode(found[1]))

    def result(self, name):
        found = self.found[name]
        self.assertNotIn("error", found, found)
        return found

    def test_moments(self):
        self.assertEqual(self.result("moments"), [
            [2, "00:20", ["Knight"], "camp"],
            [2, "00:10", ["Ranger"], "camp"],
            [2, "00:05", [], "camp"],
            [1, "23:50", ["Wizard", "Ranger"], None],
            [1, "23:00", [], "camp"],
            [2, "00:20", [], "town"],
        ])

    def test_more_moments(self):
        self.assertEqual(self.result("moreMoments"), [11, 0])

    def test_camera(self):
        c = self.result("cameraView")
        self.assertEqual(c["first"], c["target"])
        self.assertLess(c["first"][0], c["step"][0])
        self.assertLess(c["step"][0], c["end"][0])
        self.assertEqual(c["end"], c["steady"])
        self.assertEqual(c["key"][0], c["end"][0]-20)
        self.assertEqual(c["edge"], [980, 0])
        self.assertLess(c["back"][0], 980)
        self.assertEqual(c["group"], c["mean"])
        self.assertEqual(c["empty"], [490, 358])

    def test_faces_all_eight_directions(self):
        self.assertEqual(self.result("facing"), list(range(8)))

    def test_faces_where_they_walk(self):
        self.assertEqual(self.result("walking"), dict(row=4, walks=True))

    def test_whoever_leaves_walks_out_and_disappears(self):
        self.assertEqual(self.result("leaving"), dict(during=True, after=False, others=["knight", "ranger", "wizard"]))

    def test_whoever_comes_walks_in_from_the_path(self):
        self.assertEqual(self.result("coming"), dict(before=False, door=True, arrived=True))

    def test_talkers_stand_together_and_part_again(self):
        found = self.result("talking")
        self.assertEqual(found["mates"], ["knight", "wizard"])
        self.assertLess(found["during"], 15)
        self.assertGreater(found["before"], found["during"])
        self.assertGreater(found["after"], found["during"])

    def test_hides_on_the_far_side_of_a_friend(self):
        found = self.result("hiding")
        self.assertGreater(found["behind"], 5)
        self.assertLess(found["near"], 15)
        # Far enough to the side to see both, and their health.
        self.assertGreaterEqual(found["beside"], 18)

    def test_arrive_one_after_the_other(self):
        found = self.result("arriving")
        self.assertTrue(found["there"])
        self.assertGreater(found["near"], 25)

    def test_walk_around_each_other(self):
        for name, found in self.result("passing").items():
            with self.subTest(name):
                self.assertTrue(found["there"], found)
                self.assertGreater(found["near"], 6, found)
                self.assertLess(found["seconds"], 12, found)

    def test_walk_around_what_stands_there(self):
        self.assertEqual(self.result("solid"), [])

    def test_a_pose_for_what_they_do(self):
        self.assertEqual(self.result("poses"), {
            "sleep": "sleep", "train": "fight", "behind": "fight away", "rest": "sit", "fire": "sit away", "eat": "eat", "chew": "sit", "across": "sit away",
            "study": "read", "hide": None, "idle": None, "drawn": True})

    def test_healing_and_sword_cuts_play_and_stop(self):
        self.assertEqual(self.result("spells"), {"seen": ["knight slash", "wizard heal"], "after": []})

    def test_healing_light_lies_on_the_drawing(self):
        self.assertEqual(self.result("glow"), {"lit": True, "turned": 0})

    def test_ranger_shoots_at_the_target_and_at_attackers(self):
        found = self.result("shots")
        self.assertIn(found["train"], (3, 4))
        self.assertIn(found["raid"], (3, 4))
        self.assertEqual(found["rest"], 0)
        self.assertLess(found["bow"], 25)
        self.assertLess(found["miss"], 1)

    def test_fighters_dash_around_their_post(self):
        found = self.result("dashes")
        self.assertGreaterEqual(found["moved"], 3)
        self.assertLess(found["farthest"], 12)
        self.assertEqual(found["off"], 0)
        self.assertGreater(found["near"], 6)
        self.assertLess(found["pace"], found["calm"])

    def test_fighters_roll_unless_badly_hurt(self):
        self.assertEqual(self.result("rolls"), {"hurt": 0, "who": ["cleric", "knight", "ranger", "wizard"], "drawings": 6, "away": 0})

    def test_attackers_run_in_and_spread_out(self):
        found = self.result("raid")
        self.assertEqual((found["calm"], found["there"], found["after"], found["off"]), (0, 4, 0, 0))
        self.assertGreater(found["first"], 225)
        self.assertGreater(found["near"], 6)
        self.assertGreater(found["ways"], 2)

    def test_goes_to_bed_step_by_step_and_gets_up_again(self):
        found = self.result("bedtime")
        down = [step for step in found["down"] if step >= 0]
        self.assertEqual((down[0], down[-1], sorted(set(down))), (0, 11, list(range(12))))
        self.assertEqual(found["up"][:5], [10, 9, 8, 7, 6])
        self.assertTrue(found["stands"])
        self.assertEqual(found["first"], 11)

    def test_wounds_make_them_stagger_or_fall_and_a_win_makes_them_cheer(self):
        found = self.result("moves")
        self.assertTrue(found["ready"])
        self.assertEqual(found["stagger"]["steps"], ["10", ""])
        self.assertEqual(found["collapse"]["steps"], ["10", "11", "12", "11", "10", ""])
        self.assertEqual(found["won"]["steps"], ["03", "04", "03", "04", "03", "05", ""])
        self.assertGreater(found["won"]["high"], 5)
        for calm in ("scratch", "asleep", "later"):
            self.assertEqual(found[calm]["steps"], [""], calm)
        self.assertTrue(all(found[name]["over"] for name in ("stagger", "collapse", "won")))

    def test_firelight_and_shadows_at_night(self):
        found = self.result("light")
        self.assertEqual(found["day"], [1, 1, 1])
        self.assertGreater(found["fire"][0], found["edge"][0] + .2)
        self.assertGreater(found["fire"][0], found["fire"][2])
        self.assertGreater(found["to"][1], .95)

    def test_every_place_can_be_reached(self):
        self.assertEqual(self.result("reach"), [])

    def test_walks_up_the_hill(self):
        found = self.result("hill")
        self.assertEqual((found["foot"], found["top"]), (0, 20))
        self.assertLess(found["jump"], 1.5)

    def test_no_bubble_covers_someone_else(self):
        self.assertEqual(self.result("bubbles"), [])

    def test_sits_on_the_logs_and_stands_on_the_ground(self):
        found = self.result("seats")
        self.assertEqual(len({tuple(seat[:2]) for seat in found["seats"]}), 4)
        self.assertTrue(all(seat[2] > 0 for seat in found["seats"]))
        self.assertEqual(found["standing"], [0, 0, 0, 0])

    def test_whoever_has_no_seat_stands(self):
        self.assertEqual(self.result("without"), {"river": [False, False, False, True], "library": [False] * 4})

    def test_nobody_shares_a_place(self):
        for group, dots in self.result("apart").items():
            # Only one person at a time is lost, so whoever it is has the shelter to themselves.
            with self.subTest(group):
                self.assertTrue(dots > 12 or group == "deepforest shelter", dots)


if __name__ == "__main__":
    unittest.main()
