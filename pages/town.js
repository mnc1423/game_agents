// The whole neighborhood in one picture, with the party walking between places. Uses scene.js, backdrop.js and effects.js.
// One scene unit is four canvas pixels. y is where someone's feet are.
const SPOTS={library:[56,98],town:[180,98],inn:[304,98],forest:[44,186],camp:[180,186],'training ground':[304,186],far:[34,140]}
const SLOTS=[-36,-12,13,37],AROUND_FIRE=[-80,-34,34,80]
const PARTY=['wizard','knight','cleric','ranger']
const actors={},still=matchMedia('(prefers-reduced-motion: reduce)')
let backdrop=null,view={},painter=null,lastFrame=0
const FOES={wolves:'wolf',bandits:'bandit'},FOE_SPOTS=[[92,152],[122,146],[238,148],[264,160]]
// Someone's own move, once it is drawn as NAME-act-1 and so on: how long each picture stays, and the one that strikes,
// such as knight:[[90,150,60,80,130],3]. Without an entry they lunge instead.
const MOVES={}
const extra=[...PARTY.flatMap(n=>[1,2,3,4].map(i=>n+'-walk-'+i).concat(n+'-sit',(MOVES[n]?.[0]||[]).map((_,i)=>n+'-act-'+(i+1)))),'bandit','bandit-walk-1','bandit-walk-2','bandit-walk-3','bandit-walk-4','wolf','traveler']
// Someone without these pictures stands or hops instead.
for(const name of extra){const image=new Image();image.onload=()=>{art[name]=image;if(still.matches&&painter)paintNow(0)};image.src='/art/'+name+'.png'}

function spot(place,slot){
 // The parts of the deep forest share one place at the edge of the picture.
 // Whoever is far away on a quest looks smaller.
 if(FAR_AWAY[place]){const [x,y]=FAR_AWAY[place];return [x-14+slot*9,y+(slot%2?3:0),2/3]}
 const [x,y]=SPOTS[place]||SPOTS.far
 const shift=place==='camp'?AROUND_FIRE[slot]:SPOTS[place]?SLOTS[slot]:SLOTS[slot]*.7
 return [Math.round(x+shift),y+(slot%2?5:0),1]
}
// Where someone is after some time, and what they do there. Each stop is {x,y,size,kind}.
function follow(actor,now){
 while(actor.stops.length){
  const next=actor.stops[0]
  if(!actor.left){actor.left=now;actor.from=[actor.x,actor.y,actor.size];actor.takes=Math.max(1,Math.min(1500,Math.hypot(next.x-actor.x,next.y-actor.y)*12))}
  const t=(now-actor.left)/actor.takes
  if(t<1){
   actor.x=actor.from[0]+(next.x-actor.from[0])*t;actor.y=actor.from[1]+(next.y-actor.from[1])*t;actor.size=actor.from[2]+(next.size-actor.from[2])*t
   if(Math.abs(next.x-actor.from[0])>1)actor.flip=next.x<actor.from[0]
   return 'walk'
  }
  actor.x=next.x;actor.y=next.y;actor.size=next.size;actor.flip=false
  // A short look at what they did there before the next walk.
  if(actor.stops.length>1&&now-actor.left<actor.takes+600)return next.kind
  actor.stops.shift();actor.left=0
 }
 return actor.kind
}
const BUSY=['train','attempt','defend','prepare defenses','repair bridge','work','quest']
const SITTING=['rest','eat','dine','study','fed','bought','tended','nursed','comforted','take medicine','drink potion','meet traveler','hide behind']
const ROAMING=['gather','explore','search','keep watch','try to get home','forage']
const FIGHTING=['train','defend','quest','attempt'],HEALING=['tend','nurse'],PAUSE=900
function moving(name,doing,time){
 if(!FIGHTING.includes(doing)&&!(name==='cleric'&&HEALING.includes(doing))||!MOVES[name]||!art[name+'-act-'+MOVES[name][0].length]?.naturalWidth)return null
 const [lengths,strike]=MOVES[name]
 if(still.matches)return {picture:strike,hit:true}
 let left=time%(lengths.reduce((a,b)=>a+b)+PAUSE)
 for(let i=0;i<lengths.length;i++){if(left<lengths[i])return {picture:i+1,hit:i+1===strike||i===strike};left-=lengths[i]}
 return {picture:0,hit:false}
}
// Whole canvas pixels per dot keep the art sharp. Everyone ends up about 45 units tall.
const dotOf=image=>(Math.round(184/image.naturalHeight)||184/image.naturalHeight)/4
function paintActor(ctx,name,actor,doing,now){
 const plain=art[name]
 if(!plain?.naturalWidth)return
 const time=still.matches?0:now+actor.slot*700,lunge=Math.sin(time/260)>.3
 const step='-walk-'+(1+Math.floor(time/(doing==='walk'?110:210))%4)
 const move=moving(name,doing,time)
 const pose=move?.picture?'-act-'+move.picture:doing==='sleep'?'-rest':doing==='walk'||ROAMING.includes(doing)&&!still.matches?step:SITTING.includes(doing)?'-sit':BUSY.includes(doing)&&!move&&lunge?'-walk-3':!still.matches&&time%3900<130?'-rest':''
 const image=art[name+pose]?.naturalWidth?art[name+pose]:plain
 const dot=dotOf(plain)*actor.size,w=image.naturalWidth*dot,h=image.naturalHeight*dot
 // The pictures of a move have room around the figure. Shadow and signs keep to the figure itself.
 const wide=move?plain.naturalWidth*dot:w
 let x=actor.x,y=actor.y,tall=h
 ctx.fillStyle='#0b0e1766';ctx.beginPath();ctx.ellipse(x,y,doing==='sleep'?h/2:wide*.36,3,0,0,7);ctx.fill()
 if(doing==='sleep'){
  ctx.save();ctx.translate(Math.round(x-h/2),Math.round(y+1));ctx.rotate(-Math.PI/2)
  ctx.drawImage(image,0,0,w*.8,h);ctx.restore();tall=w*.8
 }else{
  if(doing==='walk'){if(image===plain)y-=Math.abs(Math.sin(time/95))*3}
  else if(BUSY.includes(doing)&&!move)x+=Math.round(Math.max(0,Math.sin(time/260))*4)
  else if(ROAMING.includes(doing))x+=Math.round(Math.sin(time/1400)*8)
  // Defenders face the nearer side. At the right edge a move goes back into the picture.
  const flip=doing==='walk'?actor.flip:ROAMING.includes(doing)&&Math.cos(time/1400)<0||!!move&&(doing==='defend'&&x<180||x>320)
  // Breathing: one row of dots lower now and then.
  if(!pose.startsWith('-walk')&&!move?.picture&&Math.sin(time/600)>.4)tall-=dot
  ctx.save();ctx.translate(Math.round(x*4)/4,Math.round(y*4)/4);if(flip)ctx.scale(-1,1)
  ctx.drawImage(image,-w/2,-tall,w,tall);ctx.restore()
  if(move)tall=plain.naturalHeight*dot
 }
 if(doing&&doing!=='walk'){
  const lift=doing==='sleep'&&!still.matches?Math.round(Math.sin(time/500)*2):0
  ctx.save();ctx.translate(Math.round(x),Math.round(y-tall-54+lift));paintIcon(ctx,doing,0);ctx.restore()
 }
 paintSigns(ctx,actor.person,doing,x,y,tall,time,move?.hit)
}
// The traveler waits beside the inn. Attackers run in from the sides and then press forward.
function paintStranger(ctx,name,{x,y,i,since},now){
 const plain=art[name]
 if(!plain?.naturalWidth)return
 const left=i===undefined?0:still.matches?0:Math.max(0,1-(now-since)/1600),fromLeft=x<180
 const image=i===undefined?plain:art[name+'-walk-'+(1+Math.floor(now/120+i)%4)]||plain
 const dot=name==='wolf'?.75:dotOf(plain)*(name==='bandit'?.75:1),w=image.naturalWidth*dot
 let tall=image.naturalHeight*dot
 if(i===undefined){if(Math.sin(now/600)>.4&&!still.matches)tall-=dot}
 else if(!still.matches){x+=(fromLeft?-140:140)*left+Math.round(Math.sin(now/230+i*2)*4);if(name==='wolf')y-=Math.abs(Math.sin(now/150+i))*3}
 ctx.fillStyle='#0b0e1766';ctx.beginPath();ctx.ellipse(x,y,w*.36,3,0,0,7);ctx.fill()
 ctx.save();ctx.translate(Math.round(x*4)/4,Math.round(y*4)/4);if(!fromLeft&&i!==undefined)ctx.scale(-1,1)
 ctx.drawImage(image,-w/2,-tall,w,tall);ctx.restore()
 if(i!==undefined)drift(ctx,still.matches?0:now+i*300,'dust',x,y-1,{n:4,life:600,rise:5,wide:20})
}
function paintTown(now){
 const ctx=painter
 ctx.setTransform(4,0,0,4,0,0);ctx.imageSmoothingEnabled=false
 ctx.drawImage(backdrop,0,0,360,200)
 const tick=still.matches?0:Math.floor(now/130)
 paintAir(ctx,view,still.matches?0:now)
 const drawn=PARTY.filter(n=>actors[n]).map(n=>[n,actors[n],follow(actors[n],now)])
 drawn.push(['fire',{y:187}])
 if(view.guest)drawn.push(['traveler',{y:97,x:254}])
 if(view.foes)FOE_SPOTS.forEach(([x,y],i)=>drawn.push([view.foes,{x,y,i,since:view.since??=now}]))
 for(const [name,actor,doing] of drawn.sort((a,b)=>a[1].y-b[1].y)){
  if(name==='traveler'||name===view.foes){paintStranger(ctx,name,actor,now);continue}
  if(name!=='fire'){paintActor(ctx,name,actor,doing,now);continue}
  for(let i=0;i<12;i++){ctx.fillStyle=['#452538','#8a5a3c'][i%2];ctx.fillRect(170+i*1.7,184+i%3,3,2)}
  for(let i=0;i<9;i++){const h=[4,8,12,16,18,15,12,7,4][i]+(tick*7+i*5)%4;ctx.fillStyle='#ff6e27';ctx.fillRect(171+i*2,185-h,2,h);ctx.fillStyle='#ffd85e';ctx.fillRect(171+i*2,185-h*.5,2,h*.5)}
  for(let i=0;i<4;i++){ctx.fillStyle='#ffd48a';ctx.fillRect(172+(i*5+tick)%17,166-(tick*2+i*9)%28,1,1)}
 }
 paintSky(ctx,view,still.matches?0:now)
 paintBars(ctx)
}
// Either one place from close up (stage.js) or the whole neighborhood.
let closeUp=true
const paintNow=now=>closeUp?paintStage(now):paintTown(now)
function frame(now){
 // About 20 pictures a second are enough for this art. The browser pauses this while the page is hidden.
 if(now-lastFrame>45){lastFrame=now;paintNow(now)}
 requestAnimationFrame(frame)
}
// Show a new state. "finished" says where everyone has been meanwhile, so that they can walk there.
function showTown(ctx,state){
 const festival=state.festival!==null&&state.minute>=state.festival
 const looks=[state.dark,state.weather,festival].join()
 if(view.looks!==looks)backdrop=paintBackdrop(state.dark,state.weather,festival)
 const foes=state.attack&&state.attack!=='tracks'?FOES[state.foe]:null
 view={looks,night:state.dark,festival,quest:state.quest,weather:state.weather,guest:state.traveler,foes,since:foes&&foes===view.foes?view.since:undefined}
 for(const person of state.characters){
  const name=person.name.toLowerCase(),slot=PARTY.indexOf(name)
  const [x,y,size]=spot(person.location,slot),kind=person.activity?.kind
  const actor=actors[name],been=(state.finished||[]).filter(e=>e.actor===person.name).slice(-4)
  const stops=[...been.map(e=>{const [x,y,size]=spot(e.place,slot);return{x,y,size,kind:e.kind}}),{x,y,size,kind}]
  if(!actor||still.matches)actors[name]={x,y,size,slot,kind,person,stops:[],left:0}
  else if(stops.every(s=>s.x===actor.x&&s.y===actor.y))Object.assign(actor,{kind,person,stops:[],left:0})
  else Object.assign(actor,{kind,person,stops:stops.filter((s,i)=>i===stops.length-1||s.x!==stops[i+1].x||s.y!==stops[i+1].y),left:0})
 }
 const first=!painter
 painter=ctx
 if(stageName==='guestroom'&&!guests(state).includes(roomOf))roomOf=guests(state)[0]||null
 showStage(state,first)
 if(still.matches)paintNow(0)
 else if(first)requestAnimationFrame(frame)
}
