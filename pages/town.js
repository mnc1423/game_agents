// The whole neighborhood in one picture, with the party walking between places. Uses art from scene.js.
// One scene unit is four canvas pixels. y is where someone's feet are.
const SPOTS={library:[56,98],town:[180,98],inn:[304,98],forest:[62,186],camp:[180,186],'training ground':[304,186],far:[34,140]}
const SLOTS=[-36,-12,13,37],AROUND_FIRE=[-80,-34,34,80]
const PARTY=['wizard','knight','cleric','ranger']
const actors={},still=matchMedia('(prefers-reduced-motion: reduce)')
let backdrop=null,view={},painter=null,lastFrame=0
const FOES={wolves:'wolf',bandits:'bandit'},FOE_SPOTS=[[92,152],[122,146],[238,148],[264,160]]
const extra=[...PARTY.flatMap(n=>[1,2,3,4].map(i=>n+'-walk-'+i).concat(n+'-sit')),'bandit','bandit-walk-1','bandit-walk-2','bandit-walk-3','bandit-walk-4','wolf','traveler']
// Someone without these pictures stands or hops instead.
for(const name of extra){const image=new Image();image.onload=()=>{art[name]=image;if(still.matches&&painter)paintTown(0)};image.src='/art/'+name+'.png'}

function spot(place,slot){
 // The parts of the deep forest share one place at the edge of the picture.
 const [x,y]=SPOTS[place]||SPOTS.far
 const shift=place==='camp'?AROUND_FIRE[slot]:SPOTS[place]?SLOTS[slot]:SLOTS[slot]*.7
 return [Math.round(x+shift),y+(slot%2?5:0)]
}
function paintBackdrop(night,weather,festival){
 const canvas=document.createElement('canvas');canvas.width=1440;canvas.height=800
 const ctx=canvas.getContext('2d');ctx.scale(4,4)
 let seed=31
 const rand=n=>Math.floor((seed=seed*16807%2147483647)/2147483647*n)
 const rect=(x,y,w,h,c)=>{ctx.fillStyle=c;ctx.fillRect(Math.floor(x),Math.floor(y),w,h)}
 const sky=ctx.createLinearGradient(0,0,0,80)
 ;(night?['#101633','#202a53','#414574']:['#444784','#ab6995','#f8957d']).forEach((c,i)=>sky.addColorStop(i/2,c))
 rect(0,0,360,100,sky)
 for(let i=0;i<50;i++)rect(rand(360),rand(30),1,1,night?'#fff4d9':'#fff4d966')
 for(let y=-9;y<=9;y++){const w=Math.round(Math.sqrt(85-y*y));rect(120-w,18+y,2*w,1,night?'#e6efff':'#ffe5a1')}
 for(let j=0;j<2;j++)for(let x=0;x<360;x+=2){const y=40+j*14+Math.floor(9*Math.sin(x/24+j)+5*Math.sin(x/9+j)+rand(3));rect(x,y,2,100-y,['#57496d','#303957'][j])}
 const pine=(x,y,h,c)=>{rect(x-1,y-h,3,h,c);for(let j=0;j<5;j++)for(let k=0;k<h*.26;k+=2){const w=Math.floor((k+1)*(.38+j*.1))+rand(2);rect(x-w,y-h+j*h*.14+k,2*w,2,c)}}
 for(let x=0;x<360;x+=7)pine(x,88,rand(18)+14,'#222d46')
 rect(0,86,360,114,night?'#1b2536':'#2b3346')
 for(let i=0;i<700;i++)rect(rand(360),87+rand(113),rand(7)+1,1,['#303047','#3a3a4c','#243247'][rand(3)])
 // Paths from every place to the camp.
 for(const [x,y] of Object.values(SPOTS))for(let i=0;i<=60;i++){const t=i/60;rect(x+(180-x)*t-7+rand(3),y+(186-y)*t-1,14,3,'#4a4350')}
 const lit=night?'#ffd27a':'#8fb0c9'
 const house=(x,w,h,wall,roof,base=90)=>{
  rect(x,base-h,w,h,wall);rect(x,base-2,w,2,'#1b1a2b')
  for(let i=0;i<w*.36;i++)rect(x-3+i,base-h-i,w+6-2*i,1,i%3?roof:'#1b1a2b')
  rect(x+w/2-4,base-13,8,13,'#3a2430');rect(x+w/2+2,base-7,1,1,'#ffbe54')
  for(const p of [.17,.72])rect(x+w*p,base-h+6,6,7,lit)
 }
 // Library, with columns and a book over the door.
 house(22,68,38,'#8b8fa8','#4d5a86');for(let i=0;i<5;i++)rect(26+i*14,56,3,33,'#c5c8d8')
 rect(50,44,5,5,'#fff5cf');rect(56,44,5,5,'#fff5cf');rect(55,43,1,7,'#9c3f3b')
 // Town, with market stalls.
 house(132,26,28,'#b98a6a','#8a3f45');house(163,30,34,'#a99a88','#4c6b57');house(199,26,27,'#b57f72','#5c4a7a')
 for(const [x,c] of [[140,'#d9534a'],[196,'#e0a13c']]){for(let i=0;i<24;i++)rect(x+i,79,1,4,i%6<3?c:'#fff5cf');rect(x,83,1,8,'#5a3b2b');rect(x+23,83,1,8,'#5a3b2b');rect(x,88,24,3,'#8a5a3c')}
 if(festival)for(let i=0;i<30;i++)rect(126+i*3.7,50+Math.abs(i%10-5)*-1+5,2,3,['#ffbe54','#d9534a','#94cf67','#7fb3e6'][i%4])
 // Inn, with a sign and a chimney.
 rect(322,30,6,16,'#5d5262');house(272,64,34,'#c9a77c','#7a3f38');for(let i=0;i<5;i++)rect(272+i*15.5,56,2,34,'#6b4630')
 rect(337,62,9,8,'#5a3b2b');rect(339,64,4,4,'#ffbe54')
 // Forest.
 for(const [x,y,h] of [[4,132,52],[20,124,44],[52,126,40],[72,130,34],[6,160,46],[92,140,30]])pine(x,y,h,night?'#14233a':'#1c3a3a')
 // Training ground: a fence, a straw figure and a target.
 for(let x=262;x<356;x+=12)rect(x,132,2,13,'#7a5a42');rect(258,135,98,2,'#8a6a4e');rect(258,141,98,2,'#8a6a4e')
 rect(342,146,3,34,'#6b4630');rect(334,152,19,3,'#8a5a3c');rect(338,150,11,16,'#d8b36a');rect(340,142,7,8,'#e6c98a')
 for(const [r,c] of [[8,'#fff5cf'],[6,'#d9534a'],[3,'#fff5cf'],[1,'#d9534a']]){ctx.fillStyle=c;ctx.beginPath();ctx.arc(268,154,r,0,7);ctx.fill()}
 for(let r=70;r>1;r-=3){ctx.fillStyle='#ff792308';ctx.beginPath();ctx.ellipse(180,182,r,r*.3,0,0,7);ctx.fill()}
 if(weather){rect(0,0,360,200,weather==='storm'?'#0c142877':'#1c254044');for(let i=0;i<55;i++)rect(rand(400)-40,rand(14)-4,rand(50)+20,rand(6)+3,weather==='storm'?'#262f47cc':'#4a5270aa')}
 ctx.font='bold 6px system-ui,sans-serif';ctx.textAlign='center'
 for(const [text,x,y] of [['Library',56,106],['Town',180,106],['Inn',304,106],['Forest',62,197],['Camp',180,197],['Training ground',304,197]]){ctx.fillStyle='#10151ecc';const w=ctx.measureText(text).width+6;ctx.fillRect(x-w/2,y-6,w,8);ctx.fillStyle='#d5deee';ctx.fillText(text,x,y)}
 return canvas
}
// Where someone is after some time, and what they do there. Each stop is {x,y,kind}.
function follow(actor,now){
 while(actor.stops.length){
  const next=actor.stops[0]
  if(!actor.left){actor.left=now;actor.from=[actor.x,actor.y];actor.takes=Math.max(1,Math.min(1500,Math.hypot(next.x-actor.x,next.y-actor.y)*12))}
  const t=(now-actor.left)/actor.takes
  if(t<1){
   actor.x=actor.from[0]+(next.x-actor.from[0])*t;actor.y=actor.from[1]+(next.y-actor.from[1])*t
   if(Math.abs(next.x-actor.from[0])>1)actor.flip=next.x<actor.from[0]
   return 'walk'
  }
  actor.x=next.x;actor.y=next.y;actor.flip=false
  // A short look at what they did there before the next walk.
  if(actor.stops.length>1&&now-actor.left<actor.takes+600)return next.kind
  actor.stops.shift();actor.left=0
 }
 return actor.kind
}
const BUSY=['train','attempt','defend','prepare defenses','repair bridge','work']
const SITTING=['rest','eat','dine','study','fed','bought','tended','nursed','comforted','take medicine','meet traveler']
const ROAMING=['gather','explore','search','keep watch','try to get home']
// Whole canvas pixels per dot keep the art sharp. Everyone ends up about 45 units tall.
const dotOf=image=>(Math.round(184/image.naturalHeight)||184/image.naturalHeight)/4
function paintActor(ctx,name,actor,doing,now){
 const plain=art[name]
 if(!plain?.naturalWidth)return
 const time=still.matches?0:now+actor.slot*700,lunge=Math.sin(time/260)>.3
 const step='-walk-'+(1+Math.floor(time/(doing==='walk'?110:210))%4)
 const pose=doing==='sleep'?'-rest':doing==='walk'||ROAMING.includes(doing)&&!still.matches?step:SITTING.includes(doing)?'-sit':BUSY.includes(doing)&&lunge?'-walk-3':time%3900<130?'-rest':''
 const image=art[name+pose]?.naturalWidth?art[name+pose]:plain
 const dot=dotOf(plain),w=image.naturalWidth*dot,h=image.naturalHeight*dot
 let x=actor.x,y=actor.y,tall=h
 ctx.fillStyle='#0b0e1766';ctx.beginPath();ctx.ellipse(x,y,doing==='sleep'?h/2:w*.36,3,0,0,7);ctx.fill()
 if(doing==='sleep'){
  ctx.save();ctx.translate(Math.round(x-h/2),Math.round(y+1));ctx.rotate(-Math.PI/2)
  ctx.drawImage(image,0,0,w*.8,h);ctx.restore();tall=w*.8
 }else{
  if(doing==='walk'){if(image===plain)y-=Math.abs(Math.sin(time/95))*3}
  else if(BUSY.includes(doing))x+=Math.round(Math.max(0,Math.sin(time/260))*4)
  else if(ROAMING.includes(doing))x+=Math.round(Math.sin(time/1400)*8)
  const flip=doing==='walk'?actor.flip:ROAMING.includes(doing)&&Math.cos(time/1400)<0
  // Breathing: one row of dots lower now and then.
  if(!pose.startsWith('-walk')&&Math.sin(time/600)>.4)tall-=dot
  ctx.save();ctx.translate(Math.round(x*4)/4,Math.round(y*4)/4);if(flip)ctx.scale(-1,1)
  ctx.drawImage(image,-w/2,-tall,w,tall);ctx.restore()
 }
 if(doing&&doing!=='walk'){
  const lift=doing==='sleep'&&!still.matches?Math.round(Math.sin(time/500)*2):0
  ctx.save();ctx.translate(Math.round(x),Math.round(y-tall-54+lift));paintIcon(ctx,doing,0);ctx.restore()
 }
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
}
function paintTown(now){
 const ctx=painter
 ctx.setTransform(4,0,0,4,0,0);ctx.imageSmoothingEnabled=false
 ctx.drawImage(backdrop,0,0,360,200)
 const tick=still.matches?0:Math.floor(now/130)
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
 if(view.weather==='storm')for(let i=0;i<150;i++){ctx.fillStyle='#a9c3e677';ctx.fillRect((i*73+400-tick*3%360)%360,(i*37+tick*11)%200,1,5)}
}
function frame(now){
 // About 20 pictures a second are enough for this art. The browser pauses this while the page is hidden.
 if(now-lastFrame>45){lastFrame=now;paintTown(now)}
 requestAnimationFrame(frame)
}
// Show a new state. "finished" says where everyone has been meanwhile, so that they can walk there.
function showTown(ctx,state){
 const festival=state.festival!==null&&state.minute>=state.festival
 const looks=[state.dark,state.weather,festival].join()
 if(view.looks!==looks)backdrop=paintBackdrop(state.dark,state.weather,festival)
 const foes=state.attack&&state.attack!=='tracks'?FOES[state.foe]:null
 view={looks,weather:state.weather,guest:state.traveler,foes,since:foes&&foes===view.foes?view.since:undefined}
 for(const person of state.characters){
  const name=person.name.toLowerCase(),slot=PARTY.indexOf(name)
  const [x,y]=spot(person.location,slot),kind=person.activity?.kind
  const actor=actors[name],been=(state.finished||[]).filter(e=>e.actor===person.name).slice(-4)
  const stops=[...been.map(e=>{const [x,y]=spot(e.place,slot);return{x,y,kind:e.kind}}),{x,y,kind}]
  if(!actor||still.matches)actors[name]={x,y,slot,kind,stops:[],left:0}
  else if(stops.every(s=>s.x===actor.x&&s.y===actor.y))Object.assign(actor,{kind,stops:[],left:0})
  else Object.assign(actor,{kind,stops:stops.filter((s,i)=>i===stops.length-1||s.x!==stops[i+1].x||s.y!==stops[i+1].y),left:0})
 }
 const first=!painter
 painter=ctx
 if(still.matches)paintTown(0)
 else if(first)requestAnimationFrame(frame)
}
