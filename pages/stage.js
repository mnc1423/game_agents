// One place as a small stage seen at an angle, with everyone who is there. Uses scene.js, places.js and effects.js.
const PARTY=['wizard','knight','cleric','ranger'],still=matchMedia('(prefers-reduced-motion: reduce)')
let view={},painter=null,lastFrame=0
const FOES={wolves:'wolf',bandits:'bandit'}
const extra=[...PARTY.flatMap(n=>[1,2,3,4].map(i=>n+'-walk-'+i).concat(n+'-sit')),'bandit','wolf','traveler']
// Someone without these pictures stands or hops instead.
for(const name of extra){const image=new Image();image.onload=()=>{art[name]=image;if(still.matches&&painter)paintStage(0)};image.src='/art/'+name+'.png'}
const BUSY=['train','attempt','defend','prepare defenses','repair bridge','work','quest']
const SITTING=['rest','eat','dine','study','fed','bought','tended','nursed','fetched','comforted','take medicine','meet traveler','hide behind','shelter','play dice','make music']
// Every stage is shown at the same size in the middle of a picture of 600 x 484 dots, three canvas pixels each.
const PAGE={wide:600,tall:484,zoom:3},STEP=2.05
let stageName='camp',STAGE=STAGES.camp,HEARTH=STAGE.look,roomOf=null
// Who hides behind someone crouches on their far side, away from the fire or from the attackers, and a little to the side to be seen.
const HIDING=['hide','hide behind'],APART=9
function cover([x,y],foes){
 const [a,b]=foes?RAIDED[0]:HEARTH,far=Math.hypot(x-a,y-b)
 const at=[x+(x-a)/far*APART,y+(y-b)/far*APART],away=([i,j])=>Math.hypot(i-HEARTH[0],j-HEARTH[1])
 return [[at[0]+5,at[1]-5],[at[0]-5,at[1]+5]].sort((p,q)=>away(q)-away(p))[0]
}
const STAGE_ART={}
let campers={}
// Everyone in the party turns to face where they walk. In a -turns picture every row is a direction, clockwise on the sheet from
// the front: S SE E NE N NW W SW. The columns are eight steps, standing with closed eyes, and sitting (SE and SW only).
const TURNING=PARTY,TURN={wide:72,tall:70,top:4,foot:60,step:85,stand:[2,3,2,1,1,1,2,3],blink:8,sit:9},turned=new Map()
let ground=null,floor=null,walkable=null,stageSpare=null
for(const name of Object.keys(STAGES).flatMap(n=>[n+'-day',n+'-night',n+'-dim',n+'-depth'])){
 const image=new Image();image.onload=()=>{STAGE_ART[name]=image;if(still.matches&&painter)paintStage(0)};image.src='/art/'+name+'.png'
}
// The drawings of a -poses picture as [row,column]. They face the right and are mirrored for the left. Those with "away" are seen from behind.
const POSE={sleep:[0,0],sit:[0,1],eat:[0,2],read:[0,3],'sit away':[1,0],care:[1,3],gather:[1,4],work:[1,5]}
const POSED={sleep:'sleep',study:'read',tend:'care',nurse:'care',gather:'gather',forage:'gather',work:'work',feed:'work',defend:'fight',train:'fight',attempt:'fight',quest:'fight'}
const EATING=['eat','dine','fed','bought','take medicine','tended','nursed']
// The eight steps of a fight in a -fight picture (row 0 from the front, row 1 from behind), a tenth of a second each. On guard they wait a little.
const FIGHT=[0,0,0,0,0,1,2,2,3,4,5,5,6,7]
// How the calm ones breathe: head and shoulders sink by a dot, or the blanket rises. Every breath takes about three seconds.
// How far clothes hang towards the viewer, over the seat of whoever sits with their back to us.
const LOUNGE=['rest','comforted']
const LAP=16,SHIN=[42,46,6]
const CALM={sleep:[38,20,34,31,-1],sit:[0,4,72,35,1],read:[0,4,72,35,1],'sit away':[0,4,72,35,1],care:[0,4,72,37,1],gather:[0,4,72,39,1],work:[0,4,72,33,1]}
// Going to sleep in a -bed picture, as [from how many milliseconds,step]. 0 and 1 yawn, 2 and 3 kneel, 4 and 5 sit and rub an eye, 6 to 10 lie down, 11 is asleep.
// They get up the other way round, without the yawn, and faster during an attack.
const BED=[[0,0],[250,1],[1000,0],[1200,2],[1450,3],[1750,4],[2000,5],[2200,4],[2400,5],[2700,6],[2950,7],[3200,8],[3500,9],[3800,10],[4200,11]]
const RISE=[[0,10],[200,9],[400,8],[600,7],[800,6],[1000,4],[1250,5],[1450,4],[1700,3],[1900,2],[2100,-1]]
// Which step someone is at, or -1 for whoever is not in bed.
function bedStep(one,now){
 if(one.kind==='sleep'&&!one.walks&&!one.leaves){one.rise=null;one.bed??=now;return still.matches?11:BED.findLast(([from])=>now-one.bed>=from)[1]}
 // Whoever has only yawned so far just walks on.
 if(one.bed==null||still.matches||now-one.bed<1200&&one.rise==null){one.bed=one.rise=null;return -1}
 one.rise??=now
 const step=RISE.findLast(([from])=>(now-one.rise)*(view.foes?3:1)>=from)[1]
 if(step<0)one.bed=one.rise=null
 return step
}
// The -moves pictures as [row,column]: a second step for some poses, how they drink a potion, and what happens to them all at once.
// All are lists of [from how many milliseconds,drawing]. A list ends with null, or begins again.
const SECOND={eat:[1,3],gather:[1,4],care:[1,5]},BREAD=['eat','dine','fed','bought']
const DRINK=[[0,[0,0]],[900,[0,1]],[2300,[0,2]],[3300,null]],JUMP=[0,4]
const ACTS={
 stagger:[[0,[1,0]],[1100,null]],
 collapse:[[0,[1,0]],[600,[1,1]],[1200,[1,2]],[5200,[1,1]],[6100,[1,0]],[6800,null]],
 cheer:[[0,[0,3]],[200,JUMP],[600,[0,3]],[800,JUMP],[1200,[0,3]],[1400,[0,5]],[2600,null]],
}
const stepOf=(list,time)=>list.findLast(([from])=>time>=from)
// What a change does to someone who is awake: a wound makes them stagger, and with little health left they go down for a moment.
// Nothing is decided here. The simulation has already taken the health away, and this only shows it.
const WOUND=15,WEAK=25
const actFor=(before,after,won)=>{
 const lost=before.health-after.health
 if([before,after].some(p=>p.activity?.kind==='sleep'))return null
 return after.health<=WEAK&&lost>=WOUND/2?'collapse':lost>=WOUND?'stagger':won?'cheer':null
}
// The drawing someone's act has now and how high they are in the air, or null once it is over.
function acting(one,now){
 if(!one.act)return null
 const time=now-(one.act.since??=now),[from,drawing]=stepOf(ACTS[one.act.name],time)
 if(!drawing||still.matches){one.act=null;return null}
 return {drawing,hop:drawing===JUMP?Math.round(8*Math.sin(Math.PI*Math.min(1,(time-from)/400))):0}
}
// Who casts what: the Knight cuts, the Mage's light bursts among attackers, and whoever is cared for heals.
const HEALING=['tended','nursed','drink potion','take medicine']
const spellOf=(name,doing,drawn)=>HEALING.includes(doing)?'heal':!drawn?.startsWith('fight')?null:name==='knight'?'slash':name==='wizard'&&doing==='defend'&&view.foes?'burst':null
const bursts=[]
// Ranger's arrows leave when the bow lets go, at this moment of a round, and wait like the bursts until everyone is painted.
const arrows=[],SHOT={at:1000,round:1400,fly:300,stays:500}
// Which pose shows what someone does while facing a row of a -turns picture. None for whoever walks, hides or just stands.
function poseFor(doing,row,bite,seated=true){
 const back=row>2&&row<6,does=POSED[doing]
 if(does)return does==='fight'&&back?'fight away':does
 if(!SITTING.includes(doing)||HIDING.includes(doing))return null
 // Whoever sits on a log looks at what everyone faces: into the fire, or at the training.
 return back&&seated?'sit away':EATING.includes(doing)&&bite?'eat':'sit'
}
for(const name of [...TURNING,...Object.values(FOES)])for(const kind of TURNING.includes(name)?['-turns','-poses','-lounge','-fight','-bed','-moves','-roll']:['-turns','-fight']){
 const image=new Image();image.onload=()=>{STAGE_ART[name+kind]=image;if(still.matches&&painter)paintStage(0)};image.src='/art/'+name+kind+'.png'
}
const stageArt=part=>STAGE_ART[stageName+part]
// How high the ground is. Between two steps it rises evenly, so nobody jumps up the stairs.
let hills=null
const rise=(x,y)=>hills?[-3,-2,-1,0,1,2,3].reduce((sum,i)=>sum+hills(x+i,y),0)/7:0
const onStage=([x,y,z=0])=>[STAGE.wide/2+STEP*(x-y),STAGE.top+STEP*(x+y)/2-2.51*(z+rise(x,y))]
// How near the ground is to the viewer there, in the measure of the depth picture.
const nearAt=(x,y)=>STEP*(.61237*(x+y)+.5*rise(x,y))
// How near every dot of the picture is to the viewer: red and green hold one number together. Blue holds the floor plan,
// a dot for every step along x and y: 1 is free and 2 is taken. With a side, a second square beside it holds the height plus 32.
function readGround(){
 const page=document.createElement('canvas');page.width=STAGE.wide;page.height=STAGE.tall
 const ctx=page.getContext('2d',{willReadFrequently:true});ctx.drawImage(stageArt('-depth'),0,0)
 const data=ctx.getImageData(0,0,STAGE.wide,STAGE.tall).data
 ground=new Float32Array(STAGE.wide*STAGE.tall)
 for(let i=0;i<ground.length;i++){const n=data[4*i]*256+data[4*i+1];ground[i]=n?n/64-100:-1e9}
 const n=STAGE.side||160,blue=(x,y)=>data[4*(Math.floor(y)*STAGE.wide+Math.floor(x))+2],inside=i=>Math.max(0,Math.min(n-1,Math.floor(i)))
 floor=data[2]?{free:(x,y)=>x>=0&&y>=0&&x<n&&y<n&&blue(x,y)===1}:null
 hills=STAGE.side?(x,y)=>blue(n+inside(x),inside(y))-32:null
 // Nobody brushes along the furniture, so what is next to it is taken as well.
 walkable=new Uint8Array(n*n)
 if(floor)for(let y=2;y<n-2;y++)for(let x=2;x<n-2;x++)walkable[y*n+x]=[[0,0],[2,0],[-2,0],[0,2],[0,-2],[1,1],[-1,1],[1,-1],[-1,-1]].every(([i,j])=>floor.free(x+i,y+j))
}
// Which row of a -turns picture faces from one place on the ground to another.
const facing=([ax,ay],[bx,by])=>(Math.round(Math.atan2(bx-ax-by+ay,bx-ax+by-ay)/(Math.PI/4))+8)%8
// One drawing out of a -turns or a -poses picture, mirrored if need be. breath: [left,top,wide,tall,down], a part that is one dot lower or higher.
function cutOut(name,row,column,flip=false,breath=null){
 const key=[name,row,column,flip,breath].join()
 if(!turned.has(key)){
  const page=document.createElement('canvas');page.width=TURN.wide;page.height=TURN.foot-TURN.top
  const ctx=page.getContext('2d',{willReadFrequently:true})
  if(flip){ctx.translate(TURN.wide,0);ctx.scale(-1,1)}
  ctx.drawImage(STAGE_ART[name],-column*TURN.wide,-row*TURN.tall-TURN.top)
  if(breath){const [x,y,w,h,down]=breath,part=()=>ctx.drawImage(STAGE_ART[name],column*TURN.wide+x,row*TURN.tall+y,w,h,x,y-TURN.top+down,w,h);if(down>0)ctx.clearRect(x,y-TURN.top,w,h);part()}
  turned.set(key,page)
 }
 return turned.get(key)
}
// The dots of a drawing, read once. Colors change with the light, so each dot is painted by itself.
const dotsOf=new Map()
function readDots(image){
 if(!dotsOf.has(image)){
  const page=document.createElement('canvas');page.width=image.width;page.height=image.height
  const ctx=page.getContext('2d',{willReadFrequently:true});ctx.drawImage(image,0,0)
  dotsOf.set(image,ctx.getImageData(0,0,page.width,page.height))
 }
 return dotsOf.get(image)
}
// The light on the floor around a place, taken from the pictures: how much darker the night is there than the day. So whoever walks
// through the shadow of a table is dark, and whoever stands at the fire is warm. Asked for once for each step of the floor.
const DARK=[.42,.44,.62],lightsOf=new Map()
// The nine by nine floor samples fit in a small patch of either painting.
function sampleLight(image,x,y){
 const [a,b]=onStage([x,y]).map(Math.round),page=document.createElement('canvas')
 page.width=37;page.height=21
 const ctx=page.getContext('2d')
 ctx.drawImage(image,a-18,b-10,37,21,0,0,37,21)
 return {data:ctx.getImageData(0,0,37,21).data,index:(i,j)=>(j-b+10)*37+i-a+18}
}
function lightAt([x,y]){
 if(!view.night)return [1,1,1]
 const key=[stageName,Math.round(x/2),Math.round(y/2)].join()
 if(!lightsOf.has(key)&&ground&&stageArt('-day')&&stageArt('-night')){
  const [day,night]=['-day','-night'].map(kind=>cameraOf()?sampleLight(stageArt(kind),x,y):readDots(stageArt(kind))),sum=[0,0,0,0,0,0]
  for(let i=-4;i<=4;i++)for(let j=-4;j<=4;j++){
   const [px,py]=onStage([x+i,y+j]).map(Math.round),o=py*STAGE.wide+px
   // Only the floor counts, not what stands in front of it.
   if(px<0||px>=STAGE.wide||py<0||py>=STAGE.tall||Math.abs(ground[o]-nearAt(x+i,y+j))>3)continue
   for(let c=0;c<3;c++){sum[c]+=day.data[4*(day.index?day.index(px,py):o)+c];sum[c+3]+=night.data[4*(night.index?night.index(px,py):o)+c]}
  }
  // Nobody is ever as dark as the darkest corner, or they could not be seen.
  // Head and shoulders are above the shadow of a table or a log, so a flame nearby always shows on them.
  const flame=Math.max(0,...STAGE.warm.map(([a,b,reach])=>1-STEP*Math.hypot(x-a,y-b)/reach))
  const floor=sum[0]>200?DARK.map((c,i)=>.12+sum[i+3]/sum[i]):DARK
  lightsOf.set(key,DARK.map((c,i)=>Math.min([1.12,1.02,.86][i],Math.max(c,floor[i],c+[.85,.6,.2][i]*flame))))
 }
 return lightsOf.get(key)||DARK
}
// Shadows on the floor. By day the sun throws them outside, at night every flame nearby does, and they turn as someone walks past it.
function shadowsOf([x,y]){
 if(!view.night)return STAGE.outside?[{to:[-.32,-.95],long:11,dark:.3}]:[]
 return STAGE.warm.map(([a,b,reach,high=14])=>{
  const far=Math.hypot(x-a,y-b),near=1-STEP*far/reach
  return {to:[(x-a)/far,(y-b)/far],long:Math.min(26,Math.max(5,20*far/Math.max(6,high))),dark:.62*Math.sqrt(Math.max(0,near)),far}
 }).filter(s=>s.far>4&&s.dark>.12).sort((p,q)=>q.dark-p.dark).slice(0,2)
}
// Half the width of a shadow from the feet to the top of the head: legs, body, head.
const shape=t=>t<.3?2.1:t<.68?2.9:t<.95?3.1*Math.sqrt(1-((t-.8)/.17)**2*.8):1.4
function paintShadows(ctx,at,wide=1){
 for(const {to:[a,b],long,dark} of shadowsOf(at)){
  const seen=new Set()
  for(let s=0;s<long;s+=.4)for(let w=-3.2;w<=3.2;w+=.4){
   const t=s/long;if(Math.abs(w)>shape(t))continue
   const x=at[0]+a*s-b*w*wide,y=at[1]+b*s+a*w*wide,[px,py]=onStage([x,y]).map(Math.round),o=py*STAGE.wide+px
   if(!inView(px,py,1,1)||seen.has(o)||px<0||px>=STAGE.wide||py<0||py>=STAGE.tall||Math.abs(ground[o]-nearAt(x,y))>2.5)continue
   seen.add(o)
   // Further away it grows weaker, in a woven pattern instead of a smooth run.
   if(t>.55&&(px+py)%2&&t>.55+.45*chance(px*7+py))continue
   ctx.globalAlpha=dark*(1-.45*t);ctx.fillStyle='#0b0e17';ctx.fillRect(px,py,1,1)
  }
 }
 ctx.globalAlpha=1
}
// Someone in bed, lying along it with the head on the pillow. The blanket covers everything below the neck.
const NECK=20,HEAD=[37,24,13]
function paintTucked(ctx,image,name){
 // Asleep on a bedroll they lie the same way as in this bed, so the head of that picture is enough.
 if(STAGE_ART[name+'-bed']){
  const {width:w,data}=readDots(cutOut(name+'-bed',0,11,false)),[X,Y]=onStage(STAGE.bed).map(Math.round),light=lightAt(STAGE.bed),[a,b,far]=HEAD
  for(let y=-far;y<=far;y++)for(let x=-far;x<=far;x++){
   const o=4*((b+y)*w+a+x)
   if(Math.hypot(x,y)>far||y+x*.45>9||!data[o+3])continue
   ctx.fillStyle=`rgb(${light.map((c,k)=>Math.round(data[o+k]*c))})`;ctx.fillRect(X+6+x,Y-1+y,1,1)
  }
  return [X+4,Y+8,18]
 }
 const {width:w,height:h,data}=readDots(image),[X,Y]=onStage(STAGE.bed).map(Math.round),light=lightAt(STAGE.bed)
 for(let y=-w;y<w;y++)for(let x=-w;x<w;x++){
  // One dot down the drawing is a step to the lower right, one dot to its left a step to the lower left.
  const j=Math.floor(y+x/2),i=Math.floor(w/2-y+x/2),o=4*(j*w+i)
  if(j<0||j>=Math.min(NECK,h)||i<0||i>=w||!data[o+3])continue
  ctx.fillStyle=`rgb(${light.map((c,k)=>Math.round(data[o+k]*c))})`;ctx.fillRect(X+x,Y+y,1,1)
 }
 return [X+4,Y+8,18]
}
// Someone or something standing at a place, hidden where a thing of the camp is nearer, and lit by the fire at night.
function paintStanding(ctx,image,at,{flip=false,flat=false,lift=0,hop=0,sink=0,lap=0,shin=0}={}){
 const {width:W,height:H,data}=readDots(image)
 const [X,Y]=onStage(at).map(Math.round),foot=nearAt(at[0],at[1])+STEP*(.61237*lap+.5*(at[2]||0))
 stageSpare||=document.createElement('canvas');stageSpare.width=W;stageSpare.height=H
 const spare=stageSpare.getContext('2d'),page=spare.createImageData(W,H)
 const light=lightAt(at)
 const left=X-Math.floor(W/2),top=Y-H+1-lift-hop+sink
 // Whoever swims is under water from the waist down.
 for(let y=0;y<H-sink;y++)for(let x=0;x<W;x++){
  const i=4*(y*W+(flip?W-1-x:x))
  if(!data[i+3])continue
  const px=left+x,py=top+y
  if(!inView(px,py,1,1))continue
  // The lower leg hangs down on the far side of the seat. shin: 1 to the right, -1 to the left.
  const near=shin&&y>=SHIN[1]&&(shin>0?x:W-1-x)>=SHIN[0]?foot-STEP*.61237*(lap+SHIN[2]):foot
  if(px>=0&&px<STAGE.wide&&py>=0&&py<STAGE.tall&&ground[py*STAGE.wide+px]>near+(H-1-y)*.41+4)continue
  const o=4*(y*W+x);for(let c=0;c<3;c++)page.data[o+c]=data[i+c]*light[c];page.data[o+3]=255
 }
 spare.putImageData(page,0,0)
 // The shadow lies on the floor, so whatever stands in front of the floor covers it. A bed on the ground has none.
 const wide=flat?0:Math.round(Math.min(11,W*.36)),high=3
 if(sink){ctx.fillStyle='#e4f8fc99';for(let i=-9;i<=9;i++)if((i+99)%4)ctx.fillRect(X+i,Y+(Math.abs(i)<7?1:0),1,1)}
 ctx.fillStyle='#0b0e1755'
 if(!flat&&!sink)for(let j=-high;j<=high;j++)for(let i=-wide;i<=wide;i++){
  const px=X+i,py=Y+j
  if((i/wide)**2+(j/high)**2>1||px<0||px>=STAGE.wide||py<0||py>=STAGE.tall||ground[py*STAGE.wide+px]>foot+.61237*2*j/STEP+2.5)continue
  ctx.fillRect(px,py,1,1)
 }
 if(!flat&&!lift)paintShadows(ctx,at,wide/11)
 ctx.drawImage(stageSpare,left,top)
 return [X,Y-lift-hop,H]
}
function paintCampfire(ctx,now){
 const [x,y]=onStage(HEARTH).map(Math.round),turn=Math.floor(now/110)
 for(const [color,wide,tall] of [['#d6481e',13,38],['#ff8a28',10,29],['#ffce54',7,20],['#fff6c8',4,11]]){
  ctx.fillStyle=color
  for(let i=-14;i<15;i++){
   const a=turn*1.05,high=Math.round(tall*Math.max(0,1-Math.pow(Math.abs(i-1.2*Math.sin(a))/wide,1.5))*(.8+.2*Math.sin(i*1.7+a)+.1*Math.sin(i*.9-2*a)))
   if(high>1)ctx.fillRect(x+i,y-1-high,1,high+3-(Math.abs(i)>>2))
  }
 }
 for(let i=0;i<8;i++){const t=(now/2100+i/8)%1;ctx.globalAlpha=1-t;ctx.fillStyle='#ffc850';ctx.fillRect(Math.round(x+8*Math.sin(i*2.1+t*3)),Math.round(y-20-t*52),1,1)}
 ctx.globalAlpha=1
}
// In an attack everyone at camp runs, and so does whoever flees.
const runs=one=>!!view.foes&&stageName==='camp'||one.kind==='flee'
// Walk along the way at an even speed. Returns whether they are still walking.
function along(one,now){
 if(!one.way.length)return false
 if(one.left==null){one.left=now;one.pace=runs(one)?10:22}
 one.from??=one.at
 const [a,b]=[one.from,one.way[0]],[ax,ay]=onStage(a),[bx,by]=onStage(b)
 const t=still.matches?1:(now-one.left)/(one.rolls?ROLL:Math.max(1,Math.hypot(bx-ax,2*(by-ay))*one.pace))
 one.part=t
 if(Math.abs(bx-ax)>1)one.flip=bx<ax
 if(bx!==ax||by!==ay)one.row=facing(a,b)
 if(t<1){one.at=[0,1,2].map(i=>(a[i]||0)+((b[i]||0)-(a[i]||0))*t);return true}
 one.at=b;one.way.shift();one.from=null;one.left=null;one.rolls=false
 return along(one,now)
}
// Nobody walks through anybody. ROOM: how near two may pass, in the measure of the ground. Whoever gives way stops a little earlier.
// ROLL: how long a dodge roll takes.
const ROOM=6.5,DASH=11,ROLL=600,apart=([a,b],[c,d])=>Math.hypot(a-c,b-d)
// Everyone else who is on the floor. Whoever stands right at the goal, such as a friend to hide behind, is not in the way.
const others=(one,goal,now)=>Object.values(campers).filter(o=>o!==one&&!(o.wait>now)&&!(o.gone&&!o.walks)&&!(o.at[2]>0)&&apart(o.at,goal)>=ROOM)
// Take the next step, or wait for someone who crosses, or find a way around someone who stands there. Returns whether they are still on their way.
function step(one,now){
 const since=now-(one.seen??now),before={...one,way:[...one.way]},stairs=one.way.findIndex(p=>p.length>2),goal=one.way[stairs<0?one.way.length-1:stairs]
 one.seen=now;one.halts=false
 const walks=along(one,now)
 if(still.matches||!goal||before.at[2]>0||one.at[2]>0||one.squeezes>now)return walks
 const meets=others(one,goal,now).find(o=>{const far=apart(one.at,o.at),yields=o.walks&&!o.halts&&o.slot<one.slot;return far<ROOM+(yields?3:0)&&far<apart(before.at,o.at)-1e-6})
 if(!meets){one.stuck=null;return walks}
 Object.assign(one,{at:before.at,way:before.way,from:before.from,left:before.left===null?null:before.left+since,flip:before.flip,row:before.row,halts:true})
 one.stuck??=now
 // Better to brush past each other than to stand there forever.
 if(now-one.stuck>2500){one.stuck=null;one.squeezes=now+1500}
 else if((!meets.walks||meets.halts)&&!(one.turned>now-400))Object.assign(one,{turned:now,way:[...route(one.at,goal,one),...stairs<0?[]:one.way.slice(stairs+1)],from:null,left:null,rolls:false})
 return true
}
// Where a speech bubble touches nobody else: right or left above the head, or else further out.
function bubbleFor(one,x,y,tall){
 const others=Object.values(campers).filter(o=>o!==one&&!o.gone).map(o=>onStage(o.at))
 const free=([i,j])=>others.every(([a,b])=>x+i+9<a-16||x+i>a+16||y-tall+j+7<b-58||y-tall+j>b)
 const places=[[7,-7],[-16,-7],[17,4],[-26,4],[19,16],[-28,16],[7,-16],[-16,-16]]
 return places.find(free)||places[0]
}
// In an attack the arrow flies at whoever is where they look, otherwise at the target they train with.
function shoot(one,time,look,front,left){
 const turn=Math.floor((time-SHOT.at)/SHOT.round),t=time-SHOT.at-turn*SHOT.round
 if(one.shot?.turn!==turn){
  // A shot that would start in the middle waits for the next round.
  if(t>120)return
  const foe=view.foes&&foes.slice().sort((a,b)=>apart(a.at,look)-apart(b.at,look))[0],[x,y]=onStage(one.at),[i,j]=onStage(foe?foe.at:look)
  one.shot={turn,from:[x+(left?-18:18),y-(front?24:34)],to:[i,j-(!foe?30:view.foes==='wolf'?13:24)]}
 }
 if(t<SHOT.fly+SHOT.stays)arrows.push([one.shot,t])
}
function paintCamper(ctx,name,one,now){
 const plain=art[name];if(!plain?.naturalWidth)return
 const raid=stageName==='camp'&&view.foes,time=still.matches?0:now+one.slot*700,walks=one.walks&&!one.halts,doing=walks?'walk':one.kind,sits=SITTING.includes(doing)&&!one.stands||HIDING.includes(doing)&&!!one.person.activity?.target,asleep=doing==='sleep'
 const strikes=!still.matches&&BUSY.includes(doing)&&Math.sin(time/260)>.3
 const lying=stageName!=='guestroom'&&!walks&&STAGE_ART[name+'-bed']?bedStep(one,now):-1
 const pose=asleep?'-rest':walks?'-walk-'+(1+Math.floor(time/120)%4):sits?'-sit':strikes?'-walk-3':!still.matches&&time%3900<130?'-rest':''
 let image=art[name+pose]?.naturalWidth?art[name+pose]:plain
 // Between two walks they face the fire or what they work on, and in an attack the way the attackers come from.
 const mate=!walks&&campers[one.mate],look=one.halts&&one.way[0]?one.way[0]:raid?RAIDED[0]:mate&&!mate.gone?mate.at:one.look||HEARTH
 let flip=walks?one.flip:raid?false:look[0]-look[1]<one.at[0]-one.at[1]
 // Whoever staggers, falls or cheers does so where they are, and only then goes on.
 const act=STAGE_ART[name+'-moves']&&stageName!=='guestroom'?acting(one,now):null
 let tucked=false,over=0,lap=one.lap||0,shin=0,drawn=null,hop=0,hit,spell=null,left=false
 if(STAGE_ART[name+'-turns']){
  const row=walks?one.row??0:sits||asleep?(flip?7:1):facing(one.at,look)
  const column=walks?Math.floor(time/(one.pace<22?TURN.step*.6:TURN.step))%8:sits?TURN.sit:asleep||pose==='-rest'?TURN.blink:strikes?0:TURN.stand[row]
  image=walks&&one.rolls?cutOut(name+'-roll',0,Math.min(5,Math.floor(one.part*6)),row>4):cutOut(name+'-turns',row,column)
  const way=facing(one.at,look)
  drawn=walks||stageName==='guestroom'||one.stands?null:poseFor(doing,way,!still.matches&&time%2600>1500,!!one.seat)
  if(drawn?.startsWith('fight')){const at=still.matches?0:FIGHT[Math.floor(time/100)%FIGHT.length];hit=at===4||at===5;if(STAGE_ART[name+'-fight'])image=cutOut(name+'-fight',drawn==='fight'?0:1,at,way>4)
   if(name==='ranger'&&!still.matches&&(raid||stageName==='training'))shoot(one,time,look,drawn==='fight',way>4)}
  else if(drawn&&STAGE_ART[name+'-poses']){image=cutOut(name+'-poses',...POSE[drawn],asleep||sits?flip:way>4,!still.matches&&Math.sin(time/500)>.2?CALM[drawn]:null);tucked=asleep;over=drawn==='sit away'&&STAGE.logs?4:0;if(drawn==='sit away'){lap=LAP;shin=flip?-1:1}}
  // Whoever rests on a log or a bench has room for a hand beside them.
  if(drawn==='sit'&&LOUNGE.includes(doing)&&STAGE.outside&&one.seat>1&&STAGE_ART[name+'-lounge']){image=cutOut(name+'-lounge',0,0,flip,!still.matches&&Math.sin(time/500)>.2?CALM.sit:null)}
  if(STAGE_ART[name+'-moves']&&stageName!=='guestroom'&&!walks){
   // The second step, about half of the time.
   const again=drawn==='sit'&&BREAD.includes(doing)?'eat':drawn!=='eat'&&drawn
   if(SECOND[again]&&!still.matches&&(again==='eat'||time%2400>1200))image=cutOut(name+'-moves',...SECOND[again],again==='eat'?flip:way>4)
   const at=doing==='drink potion'?still.matches?[0,1]:stepOf(DRINK,time%3300)[1]:doing==='attend festival'?still.matches?[0,5]:stepOf(ACTS.cheer,(now+one.slot*1300)%5200)[1]:null
   if(at){image=cutOut(name+'-moves',...at,way>4);if(at===JUMP)hop=Math.round(8*Math.sin(Math.PI*(((now+one.slot*1300)%5200-200)%600)/400))}
  }
  if(act){image=cutOut(name+'-moves',...act.drawing,one.act.flip??=way>4);hop=act.hop;tucked=act.drawing.join()==='1,2';over=0}
  // Into bed, or out of it.
  if(lying>=0){image=cutOut(name+'-bed',0,lying,one.bedFlip??=flip,lying===11&&!still.matches&&Math.sin(time/500)>.2?CALM.sleep:null);tucked=lying>1;over=0}
  else one.bedFlip=null
  flip=false;left=way>4;spell=spellOf(name,doing,drawn)
 }
 const breath=!walks&&!asleep&&!strikes&&!still.matches&&Math.sin(time/600)>.4?1:0
 // The frightened tremble.
 const shake=!walks&&sits&&HIDING.includes(doing)&&!still.matches&&Math.floor(time/90)%2?.25:0
 const lift=sits&&!over&&!act?one.seat||0:0
 playSpell(one,still.matches?null:spell,time,{flip:left,image,lift})
 const feet=onStage([one.at[0]-over,one.at[1]-over]).map(Math.round)
 paintSpell(ctx,one,'back',...spell==='burst'?onStage(RAIDED[0]).map(Math.round):feet)
 const [x,y,high]=asleep&&stageName==='guestroom'?paintTucked(ctx,image,name):paintStanding(ctx,image,tucked?[one.at[0]+5,one.at[1]+5]:[one.at[0]+shake-over,one.at[1]-shake-over],{flip,flat:tucked,lift,lap:sits&&!act?lap:0,shin:sits&&!act?shin:0,hop,sink:doing==='swim'?19+Math.round(Math.sin(time/500)):0})
 if(spell==='burst')bursts.push(one)
 else paintSpell(ctx,one,'front',...feet)
 // Someone lying on the ground is not as high as their picture.
 const tall=high-(tucked?14:0)
 // A sign that would cover someone further back moves aside.
 const behind=Object.values(campers).filter(o=>o!==one&&!o.gone).map(o=>onStage(o.at)).find(([i,j])=>Math.abs(i-x)<18&&j<y&&y-tall-10<j&&y-tall-2>j-48)
 const aside=behind?(behind[0]>x?-1:1)*(20-Math.abs(behind[0]-x)):0
 const quiet=lying>=0&&lying<11||!!act
 if(doing&&doing!=='walk'&&!quiet){ctx.save();ctx.translate(x+aside,y-tall-54-breath);paintIcon(ctx,doing,0);ctx.restore()}
 // Steps of an hour or more pass over a chat, and it takes a moment to get there. It shows once they stand together.
 paintSigns(ctx,{...one.person,bubble:bubbleFor(one,x,y,tall),chatting:mate?one.talks&&!mate.walks:one.person.chatting&&!one.mate},quiet?null:doing,x,y,tall,time,hit)
}
// The way over the floor from one place to another, around everything that stands there. For whom: around the others too, if there is room.
function route(from,to,one=null){
 if(!floor)return [to]
 const n=STAGE.side||160,cell=([x,y])=>[Math.floor(x),Math.floor(y)],free=walkable.slice()
 if(one)for(const {at:[a,b]} of others(one,to,performance.now()).filter(o=>!o.way.length||o.halts))for(let y=2;y<n-2;y++)for(let x=2;x<n-2;x++)if(Math.hypot(x+.5-a,y+.5-b)<ROOM+1)free[y*n+x]=0
 const nearest=([x,y])=>{let best=-1,far=1e9;for(let i=0;i<n*n;i++)if(free[i]){const d=Math.hypot(i%n-x,Math.floor(i/n)-y);if(d<far){far=d;best=i}}return best}
 const start=nearest(cell(from)),end=nearest(cell(to)),before=new Int32Array(n*n).fill(-1),queue=[end]
 const direct=()=>one?route(from,to):[to]
 if(start<0)return direct()
 before[end]=end
 for(let k=0;k<queue.length&&before[start]<0;k++)for(const step of [1,-1,n,-n,n+1,n-1,-n+1,-n-1]){const next=queue[k]+step;if(free[next]&&before[next]<0){before[next]=queue[k];queue.push(next)}}
 if(before[start]<0)return direct()
 const cells=[start];while(cells.at(-1)!==end)cells.push(before[cells.at(-1)])
 // Straight on wherever nothing is in between.
 const clear=(a,b)=>{const ax=a%n,ay=Math.floor(a/n),bx=b%n,by=Math.floor(b/n),m=2*Math.max(Math.abs(bx-ax),Math.abs(by-ay),1);for(let i=0;i<=m;i++)if(!free[Math.round(ay+(by-ay)*i/m)*n+Math.round(ax+(bx-ax)*i/m)])return false;return true}
 const way=[];let at=0
 while(at<cells.length-1){let far=at+1;for(let i=cells.length-1;i>at;i--)if(clear(cells[at],cells[i])){far=i;break}way.push([cells[far]%n+.5,Math.floor(cells[far]/n)+.5]);at=far}
 return [...way,to]
}
// Attackers. Each runs over the bridge, one behind the other, to a place in front of the party, fights whoever is nearest, and changes places now and then.
let foes=[],foesOn=null
const AROUND=[[0,0],[-3,3],[3,-3],[-3,-3],[3,3]]
function comeIn(now){
 view.stageSince??=now;foesOn=view.stageSince
 foes=RAIDED.map((spot,i)=>({spot,at:still.matches?spot:[232+9*[0,3,1,2][i],134+2*(i%2)],to:still.matches?spot:BRIDGE,wait:now+260*i,turn:0,row:4}))
}
function moveFoe(foe,i,now){
 const past=Math.min(100,now-(foe.seen??now));foe.seen=now;foe.runs=false
 if(still.matches||now<foe.wait)return
 const far=apart(foe.at,foe.to)
 if(far>.3){
  // A wolf is faster than a bandit.
  const go=Math.min(far,past*(view.foes==='wolf'?.021:.015)),next=[0,1].map(k=>foe.at[k]+(foe.to[k]-foe.at[k])*go/far)
  if(foes.some(o=>o!==foe&&apart(o.at,next)<ROOM&&apart(o.at,next)<apart(o.at,foe.at))){foe.to=foe.at;return}
  foe.row=facing(foe.at,foe.to);foe.at=next;foe.runs=true;foe.next=now+2600+900*chance(++foe.turn*5+i)
 }else if(foe.to===BRIDGE)foe.to=foe.spot
 else if(now>(foe.next??0)){
  const [a,b]=AROUND[Math.floor(chance(++foe.turn*3+i*11)*5)];if(floor?.free(foe.spot[0]+a,foe.spot[1]+b))foe.to=[foe.spot[0]+a,foe.spot[1]+b];foe.next=now+2600
 }
}
function paintFoe(ctx,foe,i,now){
 const name=view.foes,time=still.matches?0:now+i*430
 if(!STAGE_ART[name+'-turns']){if(art[name]?.naturalWidth)paintStanding(ctx,art[name],foe.at,{flip:true});return}
 if(now<foe.wait&&!still.matches)return
 const near=Object.values(campers).filter(o=>!o.gone&&!(o.wait>now)).sort((a,b)=>apart(a.at,foe.at)-apart(b.at,foe.at))[0]
 const row=foe.runs?foe.row:facing(foe.at,near?.at||HEARTH),back=row>2&&row<6
 const image=foe.runs?cutOut(name+'-turns',row,Math.floor(time/(name==='wolf'?70:TURN.step))%8)
  :STAGE_ART[name+'-fight']?cutOut(name+'-fight',back?1:0,still.matches?0:FIGHT[Math.floor(time/100)%FIGHT.length],row>4):cutOut(name+'-turns',row,8)
 paintStanding(ctx,image,foe.at)
}
// Strings of colored lamps during a festival.
function paintLanterns(ctx,now){
 for(const [a,b,sag] of STAGE.strings){
  const [ax,ay]=onStage(a),[bx,by]=onStage(b)
  for(let i=0;i<=60;i++){
   const t=i/60,x=Math.round(ax+(bx-ax)*t),y=Math.round(ay+(by-ay)*t+sag*t*(1-t)+Math.sin(now/900+t*5)*.8)
   ctx.fillStyle='#2a2440';ctx.fillRect(x,y,1,1)
   if(i%10===5){const color=['#ffbe54','#e8505b','#94cf67','#8fc7ff'][(i-5)/10%4];if(view.night)glow(ctx,x+1,y+3,9,color,.5);ctx.fillStyle=color;ctx.fillRect(x-1,y+1,4,5);ctx.fillStyle='#fff5cf';ctx.fillRect(x,y+2,1,2)}
  }
 }
}
// The fireworks of the festival in town, seen from here: far away, behind the trees, on both sides of the camp.
const ROCKETS=[[95,95],[505,110],[185,50],[425,52],[45,165],[560,185]],SPARKS=['#ffbe54','#e8505b','#94cf67','#8fc7ff','#c9a2ff']
function paintRockets(ctx,now){
 for(let j=0;j<3;j++){
  const at=now/3300+j/3,t=still.matches?.6:at%1,turn=still.matches?j:Math.floor(at)*3+j,[a,b]=ROCKETS[turn*5%6]
  const x=a*STAGE.wide/600+(chance(turn)-.5)*36,y=b+(chance(turn+5)-.5)*26,color=SPARKS[turn%5]
  if(t<.3){ctx.fillStyle='#fff5cf';ctx.fillRect(Math.round(x),Math.round(240-(240-y)*t/.3),1,5);continue}
  const s=(t-.3)/.7
  if(s<.5)glow(ctx,x,y,34,color,.35*(1-2*s))
  ctx.globalAlpha=1-s*s
  for(let i=0;i<40;i++){
   const angle=i/40*6.283,far=[30,21,12][i%3]*Math.sqrt(s)
   for(const [back,ink] of [[0,i%3===2?'#fff5cf':color],[3,color]]){ctx.fillStyle=ink;ctx.fillRect(Math.round(x+Math.cos(angle)*Math.max(0,far-back)),Math.round(y+Math.sin(angle)*Math.max(0,far-back)+s*s*16),back?1:2,back?1:2)}
  }
  ctx.globalAlpha=1
 }
}
// From 0 to about a half, never the same for long.
const flicker=now=>Math.max(0,Math.min(.55,.2+.13*Math.sin(now/137)+.1*Math.sin(now/59+1)+.12*Math.sin(now/410)))
// Light on flowing water: short glints run along a stream, and streaks and foam down a waterfall. Whatever stands in front hides them.
function paintWater(ctx,now){
 const {stream,fall}=STAGE,bright=view.night?'#8fb4dc':'#e4f8fc'
 const dash=([x,y,z],wide,high,strong)=>{
  const [i,j]=onStage([x,y,z]).map(Math.round)
  for(let k=0;k<wide;k++){const at=j*STAGE.wide+i+k;if(ground[at]>STEP*.61237*(x+y)+z+3)continue;ctx.globalAlpha=strong;ctx.fillRect(i+k,j,1,high)}
 }
 ctx.fillStyle=bright
 if(stream)for(let i=0;i<stream.glints;i++){
  const t=(chance(i)+now/stream.takes)%1,[x,y]=stream.way(t),[a,b]=stream.way(Math.min(1,t+.01)),long=Math.hypot(a-x,b-y)||1,off=(chance(i+50)*2-1)*stream.wide
  const strong=(view.night?.35:.7)*Math.max(0,Math.sin(now/700+i*2.1))*Math.min(1,12*t,12*(1-t));if(strong>.05)dash([x-(b-y)/long*off,y+(a-x)/long*off,stream.high||0],3+Math.floor(chance(i+9)*4),1,strong)
 }
 if(fall)for(let i=0;i<30;i++){
  const t=(chance(i)+now/(900+500*chance(i+70)))%1,at=fall.from+(fall.to-fall.from)*chance(i+20)
  dash([...fall.y?[at,fall.y]:[fall.x,at],(fall.low||0)+fall.high*(1-t*t)],1,3+Math.round(5*t),view.night?.3:.65)
  if(i<14&&!fall.y)dash([fall.x+3+7*chance(i+40)+3*t,at,5*Math.sin(Math.PI*t)],2,1,(view.night?.4:.8)*(1-t))
 }
 ctx.globalAlpha=1
}
// Keep the fraction for the next step. Only whole dots reach the canvas.
let lens=null,selected='',drag=null
function cameraOf(){
 if(!STAGE.view)return lens=null
 if(lens?.stage!==STAGE||lens.view!==STAGE.view)lens={stage:STAGE,view:STAGE.view,x:0,y:0,left:0,top:0}
 return lens
}
const limit=(x,end)=>Math.max(0,Math.min(end,x))
function framePlace(now,people){
 const c=cameraOf()
 if(!c)return
 if(!c.manual){
  const who=people.find(o=>o.person.name===selected)
  const points=who?[onStage(who.at)]:people.length?people.map(o=>onStage(o.at)):[onStage(STAGE.look)]
  const ease=still.matches||c.time==null?1:1-Math.exp(-Math.max(0,now-c.time)/180)
  for(const [i,key,size] of [[0,'x',STAGE.wide],[1,'y',STAGE.tall]]){
   const middle=points.reduce((sum,p)=>sum+p[i],0)/points.length
   const goal=limit(Math.round(middle-STAGE.view[i]/2),size-STAGE.view[i])
   c[key]+=ease*(goal-c[key])
  }
 }
 c.time=now
 c.left=Math.round(c.x);c.top=Math.round(c.y)
 painter.translate(-c.left,-c.top)
}
function inView(x,y,w,h){
 const camera=cameraOf()
 return !camera||x+w>camera.left&&y+h>camera.top&&x<camera.left+STAGE.view[0]&&y<camera.top+STAGE.view[1]
}
function pan(x,y){
 const camera=cameraOf()
 if(!camera)return
 camera.x=limit(Math.round(x),STAGE.wide-STAGE.view[0])
 camera.y=limit(Math.round(y),STAGE.tall-STAGE.view[1])
 camera.manual=true
 if(still.matches)paintStage(0)
}
function follow(){
 const camera=cameraOf()
 drag=null
 if(camera)camera.manual=false
 if(camera&&still.matches)paintStage(0)
}
function cameraControls(canvas){
 const button=document.getElementById('cameraTools')
 if(button)document.getElementById('follow').onclick=follow
 canvas.ondblclick=follow
 canvas.onkeydown=e=>{
  const camera=cameraOf()
  const step={ArrowLeft:[-20,0],ArrowRight:[20,0],ArrowUp:[0,-20],ArrowDown:[0,20]}[e.key]
  if(!camera||!step)return
  e.preventDefault();pan(camera.left+step[0],camera.top+step[1])
 }
 canvas.onpointerdown=e=>{
  const camera=cameraOf()
  if(!camera||!e.isPrimary||e.button)return
  const box=canvas.getBoundingClientRect()
  const scale=Math.min(box.width/STAGE.view[0],box.height/STAGE.view[1])
  drag={camera,id:e.pointerId,x:e.clientX,y:e.clientY,left:camera.left,top:camera.top,scale}
  e.currentTarget.setPointerCapture(e.pointerId)
 }
 canvas.onpointermove=e=>{
  if(!drag||drag.camera!==cameraOf()||drag.id!==e.pointerId)return
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y
  if(Math.hypot(dx,dy)>3)pan(drag.left-dx/drag.scale,drag.top-dy/drag.scale)
 }
 canvas.onpointerup=canvas.onpointercancel=canvas.onlostpointercapture=e=>{if(drag?.id===e.pointerId)drag=null}
 const handle=document.getElementById('pan')
 if(handle)for(const event of ['pointerdown','pointermove','pointerup','pointercancel','lostpointercapture'])handle['on'+event]=canvas['on'+event]
}
function paintStage(now){
 const ctx=painter,picture=stageArt(view.night?'-night':'-day'),left=(PAGE.wide-STAGE.wide)/2,top=Math.floor((PAGE.tall-STAGE.tall)/2)
 const [w,h]=STAGE.view||[PAGE.wide,PAGE.tall],canvas=ctx.canvas
 const camera=cameraOf()
 if(canvas.hasAttribute('data-pan')!==!!camera||canvas.width!==w*PAGE.zoom||canvas.height!==h*PAGE.zoom){
  canvas.toggleAttribute('data-pan',!!camera)
  canvas.width=w*PAGE.zoom;canvas.height=h*PAGE.zoom
  canvas.style.touchAction=camera?'pan-y pinch-zoom':''
  if(camera)canvas.tabIndex=0
  else canvas.removeAttribute('tabindex')
  const button=document.getElementById('cameraTools')
  if(button)button.hidden=!camera
 }
 ctx.setTransform(PAGE.zoom,0,0,PAGE.zoom,0,0);ctx.imageSmoothingEnabled=false;ctx.clearRect(0,0,w,h)
 if(!picture||!stageArt('-depth'))return
 if(!camera)ctx.translate(left,top)
 if(!ground)readGround()
 const party=view.festival&&view.weather!=='storm'
 // A chat is over: they part, even while time stands still.
 if(Object.values(campers).some(o=>o.talks&&!o.person.chatting&&now>o.until))showStage({...latest,talked:null},false)
 const people=[]
 const drawn=stageName==='camp'?[[HEARTH,()=>paintCampfire(ctx,still.matches?0:now)]]:[]
 if(view.guest&&STAGE.guest&&art.traveler?.naturalWidth)drawn.push([STAGE.guest,()=>paintStanding(ctx,art.traveler,STAGE.guest)])
 for(const name of PARTY){
  const one=campers[name];if(!one)continue
  // Several who come together walk in one after the other.
  if(one.wait>now)continue
  // Out of the blanket first, then off.
  const lies=one.bed!=null&&stageName!=='guestroom'&&(one.kind!=='sleep'||one.leaves)&&bedStep(one,now)>=0
  const acts=!lies&&STAGE_ART[name+'-moves']&&stageName!=='guestroom'&&!!acting(one,now)
  one.walks=lies||acts?false:step(one,now);if(lies||acts)one.seen=now
  // Whoever has left disappears at the end of the path.
  if(one.leaves&&!one.walks&&!lies&&!acts){delete campers[name];continue}
  // Behind a door upstairs.
  if(one.gone&&!one.walks)continue
  stroll(name,one,now);sidestep(name,one,now)
  if(camera&&!one.leaves)people.push(one)
  drawn.push([one.at,()=>paintCamper(ctx,name,one,now)])
 }
 if(view.foes&&stageName==='camp'){if(foesOn!==view.stageSince||!foes.length)comeIn(now);foes.forEach((foe,i)=>{moveFoe(foe,i,now);drawn.push([foe.at,()=>paintFoe(ctx,foe,i,now)])})}
 else foes=[]
 framePlace(now,people)
 const background=image=>camera?ctx.drawImage(image,camera.left,camera.top,w,h,camera.left,camera.top,w,h):ctx.drawImage(image,0,0)
 if(party&&view.night&&STAGE.rockets)paintRockets(ctx,now)
 background(picture)
 // The flames flicker: now and then a little of the picture with low flames shows.
 if(view.night&&stageArt('-dim')&&!still.matches){ctx.globalAlpha=flicker(now);background(stageArt('-dim'));ctx.globalAlpha=1}
 if((STAGE.stream||STAGE.fall)&&!still.matches)paintWater(ctx,now)
 // Advance everyone first. Cull whole drawings, including their signs and shadows.
 for(const [at,paint] of drawn.sort((a,b)=>a[0][0]+a[0][1]-b[0][0]-b[0][1])){
  if(camera){
   const [x,y]=onStage(at)
   if(!inView(x-100,y-120,200,180)&&!(view.foes&&inView(...onStage(RAIDED[0]).map(v=>v-120),240,240)))continue
  }
  paint()
 }
 // A spell among the attackers is in front of them all.
 for(const one of bursts.splice(0))paintSpell(ctx,one,'front',...onStage(RAIDED[0]).map(Math.round))
 for(const [shot,t] of arrows.splice(0))paintArrow(ctx,shot.from,shot.to,t/SHOT.fly,(t-SHOT.fly)/SHOT.stays)
 paintBars(ctx)
 if(STAGE.board&&view.quest?.phase==='open'){const [x,y]=onStage(STAGE.board).map(Math.round),top=y-12+Math.round(still.matches?0:Math.sin(now/350));ctx.fillStyle='#171526';ctx.fillRect(x-2,top-1,5,8);ctx.fillRect(x-2,top+7,5,5);ctx.fillStyle='#ffbe54';ctx.fillRect(x-1,top,3,6);ctx.fillRect(x-1,top+8,3,3)}
 if(party&&STAGE.strings)paintLanterns(ctx,still.matches?0:now)
 if(view.weather==='storm'&&STAGE.outside){
  // Rain only where the stage is.
  ctx.globalCompositeOperation='source-atop';ctx.fillStyle='#16203a66';ctx.fillRect(0,0,STAGE.wide,STAGE.tall)
  const fall=still.matches?0:now
  for(let i=0;i<STAGE.wide*STAGE.tall/650;i++){const y=(chance(i)*STAGE.tall+fall*.17)%STAGE.tall,x=(chance(i+1000)*STAGE.wide+STAGE.wide-y*.35)%STAGE.wide;ctx.fillStyle=i%4?'#a9c3e688':'#d5e4f5bb';ctx.fillRect(Math.round(x),Math.round(y),1,i%4?6:9)}
  ctx.globalCompositeOperation='source-over'
 }
 if(STAGE.fireflies&&view.night&&!view.weather)for(let i=0;i<16;i++){ctx.globalAlpha=still.matches?.6:Math.max(0,Math.sin(now/800+i*1.7));ctx.fillStyle='#d9f28a';ctx.fillRect(Math.round(STAGE.wide*(.13+.73*chance(i))+Math.sin(now/1700+i)*8),Math.round(STAGE.tall*(.49+.32*chance(i+9))+Math.cos(now/1300+i)*5),1,1)}
 ctx.globalAlpha=1
}
// Who sleeps at the inn has a room there. The page shows one room at a time.
const guests=state=>state.characters.filter(p=>p.location==='inn'&&p.activity?.kind==='sleep').map(p=>p.name)
const isHere=person=>stageName==='guestroom'?person.name===roomOf:person.location===STAGE.place
// Where someone stays for what they do: a place, a way up to it, and what they look at.
function placeFor(name,person){
 const slot=PARTY.indexOf(name),kind=person.activity?.kind
 if(stageName==='guestroom')return {key:'bed',at:STAGE.bedside}
 const group=SPOT_OF[kind]||kind,key=STAGE.spots[group]?group:SITTING.includes(kind)&&STAGE.spots.rest?'rest':'any',spot=STAGE.spots[key][slot],look=STAGE.looks?.[key]
 return {key:kind||view.foes?key:'idle',look:Array.isArray(look?.[0])?look[slot]:look,...(spot.up?{...spot,at:spot.up.at(-1)}:{at:spot.slice(0,2),seat:spot[2],lap:spot[3],stands:SITTING.includes(kind)&&!HIDING.includes(kind)&&spot[2]===undefined})}
}
// Where someone will be once they have arrived.
function standsAt(name,person){
 const one=campers[name],place=placeFor(name,person)
 return one&&!one.leaves&&one.key===place.key?one.way.at(-1)||one.at:place.at
}
// Who someone is with: whoever they help, are helped by, or talk to. One of the two walks over to the other.
const HELPING=['tend','nurse','feed','comfort'],CHAT=8000
function company(state){
 const pairs={},here=state.characters.filter(isHere),named=name=>here.find(p=>p.name===name)
 if(stageName==='guestroom'||view.foes)return pairs
 const pair=(goes,stays,talks)=>{
  const a=goes.name.toLowerCase(),b=stays.name.toLowerCase()
  if(a===b||pairs[a]||pairs[b]||placeFor(b,stays).up||placeFor(a,goes).up||[goes,stays].some(p=>[...HIDING,'sleep'].includes(p.activity?.kind)))return
  pairs[a]={mate:b,goes:true,talks};pairs[b]={mate:a,talks}
 }
 for(const one of here)if(HELPING.includes(one.activity?.kind)&&named(one.activity.target))pair(one,named(one.activity.target),false)
 // Those whose last chat was with each other come before someone whose partner has moved on to another.
 const partner=one=>one.chatting||state.talked?.[one.name],mutual=one=>partner(named(partner(one))||{})===one.name
 for(const one of here.toSorted((a,b)=>mutual(b)-mutual(a))){
  const old=campers[one.name.toLowerCase()],now=performance.now(),said=partner(one)
  // They stay together for a moment, because a chat is over sooner than the way there takes.
  const other=named(said)||(old?.until>now&&here.find(p=>p.name.toLowerCase()===old.mate))
  if(!other)continue
  // Whoever has nothing to do goes. If both or neither do, whoever went before, then the first.
  const mate=campers[other.name.toLowerCase()],free=!one.activity-!other.activity
  let [goes,stays]=free>0||!free&&!mate?.goes?[one,other]:[other,one]
  // Nobody talks behind the smoke if they can stand somewhere else.
  const smoke=(a,b)=>behindFire(beside(standsAt(b.name.toLowerCase(),b),campers[a.name.toLowerCase()]?.at||STAGE.entry[0]))
  if(!old?.mate&&smoke(goes,stays)&&!smoke(stays,goes))[goes,stays]=[stays,goes]
  pair(goes,stays,true)
 }
 return pairs
}
const behindFire=([x,y])=>stageName==='camp'&&Math.abs(x-y-HEARTH[0]+HEARTH[1])<12&&x+y<HEARTH[0]+HEARTH[1]
// The free place beside someone that is nearest to whoever comes, if possible not behind the fire.
function beside([x,y],[a,b]){
 const near=[[10,-10],[-10,10],[11,-3],[-3,11],[3,-11],[-11,3]].map(([i,j])=>[x+i,y+j]).filter(([i,j])=>!floor||floor.free(Math.floor(i),Math.floor(j)))
 return near.sort((p,q)=>behindFire(p)-behindFire(q)||Math.hypot(p[0]-a,p[1]-b)-Math.hypot(q[0]-a,q[1]-b))[0]||[x+8,y-8]
}
function spotFor(name,person,state,pairs){
 const {kind,target}=person.activity||{},other=target?.toLowerCase(),mate=pairs[name],find=n=>state.characters.find(p=>p.name.toLowerCase()===n)
 if(stageName==='camp'&&HIDING.includes(kind)&&campers[other]&&!campers[other].leaves)return {key:'behind '+other+!!view.foes,at:cover(standsAt(other,find(other)),state.attack==='raid')}
 if(mate?.goes)return {key:'with '+mate.mate,at:beside(standsAt(mate.mate,find(mate.mate)),campers[name]?.at||STAGE.entry[0])}
 return placeFor(name,person)
}
// Whoever has nothing to do takes a few steps now and then, looks at something and comes back. The sick and the badly hurt stay.
function stroll(name,one,now){
 const {person}=one
 if(still.matches||one.walks||one.leaves||one.key!=='idle'||one.mate||view.foes||person.illness||person.health<40||Object.values(campers).some(o=>o.key?.startsWith('behind '+name)))return
 one.idle??=now+2000+Math.random()*9000
 if(now<one.idle||!floor)return
 one.idle=now+7000+Math.random()*12000
 const home=placeFor(name,person),taken=Object.values(campers).filter(o=>o!==one).map(o=>o.way.at(-1)||o.at)
 const goals=STAGE.strolls||Object.entries(STAGE.spots).filter(([key])=>key!=='work').flatMap(([key,spots])=>spots.filter(Array.isArray).map((at,i)=>{const look=STAGE.looks?.[key];return [...at,...(Array.isArray(look?.[0])?look[i]:look||HEARTH)]}))
 const open=goals.filter(([x,y])=>[...taken,one.at].every(([a,b])=>Math.hypot(x-a,y-b)>14)),goal=open[Math.floor(Math.random()*open.length)]
 if(one.away||!goal){one.away=false;one.look=home.look;if(taken.every(([a,b])=>Math.hypot(home.at[0]-a,home.at[1]-b)>10))one.way=route(one.at,home.at,one)}
 else{one.away=true;one.look=goal.slice(2);one.way=route(one.at,goal.slice(0,2),one)}
 one.from=one.left=null
}
// Whoever fights does not stand still: between two strokes they dash or roll to one side of their post, and later back.
function sidestep(name,one,now){
 if(still.matches||one.walks||one.leaves||!view.foes||stageName!=='camp'||one.kind!=='defend'||!floor||Object.values(campers).some(o=>o.key?.startsWith('behind '+name))){if(!view.foes)one.post=null;return}
 if(one.post?.key!==one.key)one.post={key:one.key,at:one.at,next:now+1500+Math.random()*3000}
 // Not in the middle of a stroke, and not while an arrow is on its way.
 const moment=(now+one.slot*700)%SHOT.round
 if(now<one.post.next||moment<400||moment>700)return
 one.post.next=now+2600+Math.random()*3400
 const [x,y]=one.post.at,[a,b]=RAIDED[0],far=Math.hypot(x-a,y-b)||1,side=Math.random()<.5?-1:1
 const open=([i,j])=>[.25,.5,.75,1].every(t=>floor.free(one.at[0]+(i-one.at[0])*t,one.at[1]+(j-one.at[1])*t))&&[...Object.values(campers).filter(o=>o!==one).map(o=>o.way.at(-1)||o.at),...foes.map(f=>f.to)].every(p=>apart(p,[i,j])>ROOM+2)
 const aside=[side,-side].map(s=>[x-(y-b)/far*DASH*s,y+(x-a)/far*DASH*s]),goal=(apart(one.at,one.post.at)>1?[one.post.at]:aside).find(open)
 // A roll is drawn from the front only, and whoever is badly hurt does not roll.
 if(goal)Object.assign(one,{way:[goal],from:null,left:null,rolls:!!STAGE_ART[name+'-roll']&&one.person.health>WEAK&&![3,4,5].includes(facing(one.at,goal))})
}
// Down from upstairs if they are there, over the floor, and up again if the spot is there.
function wayTo(one,spot){
 const way=[]
 let from=one.at
 if(one.up&&from[2]>0){
  const near=one.up.reduce((best,p,i)=>Math.hypot(...p.map((c,k)=>c-from[k]))<Math.hypot(...one.up[best].map((c,k)=>c-from[k]))?i:best,0)
  way.push(...one.up.slice(0,near+1).reverse());from=way.at(-1)
 }
 if(spot.up)return [...way,...route(from,spot.up[0],one),...spot.up.slice(1)]
 return [...way,...route(from,spot.at,one)]
}
// Bring everyone who is here in, and let the others walk out. At first sight everyone is already in place.
let latest=null
const GAP=1300
function showStage(state,first){
 const won=!first&&stageName==='camp'&&!!state.driven_off&&!!latest&&latest.driven_off!==state.driven_off
 latest=state
 if(first)campers={}
 if(!ground&&stageArt('-depth'))readGround()
 const [door]=STAGE.entry,quick=first||still.matches,pairs=company(state)
 for(const person of state.characters){
  const name=person.name.toLowerCase(),slot=PARTY.indexOf(name),here=isHere(person)
  let one=campers[name]
  if(!here){
   if(one&&quick)delete campers[name]
   else if(one&&!one.leaves){
    // Whoever has gone upstairs and left since then comes down first.
    const way=wayTo(one,{at:door})
    Object.assign(one,{leaves:true,gone:false,key:null,way,from:null,left:null})
   }
   if(campers[name])Object.assign(campers[name],{slot,person,kind:person.activity?.kind})
   continue
  }
  const spot=spotFor(name,person,state,pairs),comes=!one
  if(one&&!quick&&!one.leaves&&!one.gone){const act=actFor(one.person,person,won);if(act)one.act={name:act}}
  if(comes)one=campers[name]={at:door,way:[],wait:quick?0:Math.max(performance.now(),...Object.values(campers).map(o=>(o.wait||0)+GAP))}
  if(comes||one.leaves||one.key!==spot.key){
   const way=quick?[]:wayTo(one,spot)
   Object.assign(one,{way,from:null,left:null,look:spot.look,idle:null,away:false},quick?{at:spot.at}:{})
  }
  Object.assign(one,{leaves:false,gone:!!spot.gone,seat:spot.seat||0,lap:spot.lap||0,stands:!!spot.stands,up:spot.up||(one.at[2]>0?one.up:null),key:spot.key,slot,person,kind:person.activity?.kind},quick?{bed:person.activity?.kind==='sleep'?-1e9:null,rise:null}:{})
  const pair=pairs[name],meets=pair?.talks&&(person.chatting||state.talked?.[person.name])
  // On one's own again: the rest of the walk to the other still happens before the way back.
  Object.assign(one,{mate:pair?.mate,goes:!!pair?.goes,talks:!!pair?.talks,until:meets?performance.now()+CHAT:pair?one.until:0})
 }
}
// Look at another place, or at the room of another guest.
function changeStage(name,state,room=null){
 lens=null
 drag=null
 stageName=name;STAGE=STAGES[name];HEARTH=STAGE.look;roomOf=room;ground=floor=walkable=hills=null
 showStage(state,true)
}
function frame(now){
 // About 20 pictures a second are enough for this art. The browser pauses this while the page is hidden.
 if(now-lastFrame>45){lastFrame=now;paintStage(now)}
 requestAnimationFrame(frame)
}
// Show a new state of the simulation.
function showState(ctx,state){
 const foes=state.attack&&state.attack!=='tracks'?FOES[state.foe]:null
 // Attackers who are already there do not come running in again.
 view={foes,stageSince:foes&&foes===view.foes?view.stageSince:undefined,night:state.dark,festival:state.festival!==null&&state.minute>=state.festival,quest:state.quest,weather:state.weather,guest:state.traveler}
 const first=!painter
 if(first)cameraControls(ctx.canvas)
 painter=ctx
 if(stageName==='guestroom'&&!guests(state).includes(roomOf))roomOf=guests(state)[0]||null
 showStage(state,first)
 if(still.matches)paintStage(0)
 else if(first)requestAnimationFrame(frame)
}
