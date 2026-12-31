// The camp as a small stage seen at an angle. The pictures come from art/iso/camp.py. Uses town.js and effects.js.
// Places on the ground are [x,y] as in camp.py: x runs down to the right, y down to the left. The fire is at 74,74.
const STAGE={wide:600,tall:462,x:300,y:134,step:2.05,zoom:3},HEARTH=[74,74]
// Where each of the four stays, and the way there from the path at the lower right, around the logs and the fire.
const ENTRY=[[136,82],[114,91],[93,93]]
const SEATS={wizard:[[74,94],[50,92]],knight:[[94,56],[87,51]],cleric:[[94,56],[62,51]],ranger:[[94,60],[109,60],[110,76]]}
// Who hides behind someone crouches on their far side, away from the fire or from the attackers.
const HIDING=['hide','hide behind'],APART=9
function cover(other,foes){
 const [x,y]=SEATS[other].at(-1),[a,b]=foes?PACK[0]:HEARTH,far=Math.hypot(x-a,y-b)
 return [x+(x-a)/far*APART,y+(y-b)/far*APART]
}
const PACK=[[119,102],[128,93],[108,114],[120,116]]
const STAGE_ART={},campers={}
// Heroes who turn to face where they walk. In a -turns picture every row is a direction, clockwise on the sheet from
// the front: S SE E NE N NW W SW. The columns are eight steps, standing with closed eyes, and sitting (SE and SW only).
const TURNING=['knight'],TURN={wide:72,tall:70,top:5,foot:60,step:85,stand:[2,3,2,1,1,1,2,3],blink:8,sit:9},turned=new Map()
let ground=null,stageSpare=null
for(const name of ['camp-day','camp-night','camp-depth']){
 const image=new Image();image.onload=()=>{STAGE_ART[name]=image;if(still.matches&&painter)paintNow(0)};image.src='/art/'+name+'.png'
}
for(const name of TURNING){
 const image=new Image();image.onload=()=>{STAGE_ART[name]=image;if(still.matches&&painter)paintNow(0)};image.src='/art/'+name+'-turns.png'
}
const onStage=([x,y])=>[STAGE.x+STAGE.step*(x-y),STAGE.y+STAGE.step*(x+y)/2]
// How near every dot of the picture is to the viewer. Red and green hold one number together.
function readGround(){
 const page=document.createElement('canvas');page.width=STAGE.wide;page.height=STAGE.tall
 const ctx=page.getContext('2d',{willReadFrequently:true});ctx.drawImage(STAGE_ART['camp-depth'],0,0)
 const data=ctx.getImageData(0,0,STAGE.wide,STAGE.tall).data
 ground=new Float32Array(STAGE.wide*STAGE.tall)
 for(let i=0;i<ground.length;i++){const n=data[4*i]*256+data[4*i+1];ground[i]=n?n/64-100:-1e9}
}
// Which row of a -turns picture faces from one place on the ground to another.
const facing=([ax,ay],[bx,by])=>(Math.round(Math.atan2(bx-ax-by+ay,bx-ax+by-ay)/(Math.PI/4))+8)%8
// One drawing out of a -turns picture. Someone lying down is cut out without the empty space around them.
function turnedArt(name,row,column,lying){
 const key=[name,row,column,lying].join()
 if(!turned.has(key)){
  let page=document.createElement('canvas'),left=0,top=TURN.top,wide=TURN.wide,tall=TURN.foot-TURN.top
  const cut=()=>{page.width=wide;page.height=tall;const ctx=page.getContext('2d',{willReadFrequently:true});ctx.drawImage(STAGE_ART[name],-column*TURN.wide-left,-row*TURN.tall-top);return ctx}
  const ctx=cut()
  if(lying){
   const {data}=ctx.getImageData(0,0,wide,tall),xs=[],ys=[]
   for(let i=0;i<wide*tall;i++)if(data[4*i+3]){xs.push(i%wide);ys.push(Math.floor(i/wide))}
   left=Math.min(...xs);wide=Math.max(...xs)-left+1;top+=Math.min(...ys);tall=Math.max(...ys)-Math.min(...ys)+1;cut()
  }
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
// Someone or something standing at a place, hidden where a thing of the camp is nearer, and lit by the fire at night.
function paintStanding(ctx,image,at,{flip=false,lying=false,lift=0}={}){
 const from=readDots(image),{width:w,height:h,data}=from,W=lying?h:w,H=lying?w:h
 const [X,Y]=onStage(at).map(Math.round),foot=.61237*STAGE.step*(at[0]+at[1])
 stageSpare||=document.createElement('canvas');stageSpare.width=W;stageSpare.height=H
 const spare=stageSpare.getContext('2d'),page=spare.createImageData(W,H)
 const far=STAGE.step*Math.hypot(at[0]-HEARTH[0],at[1]-HEARTH[1]),warm=Math.max(0,1-far/190)
 const light=view.night?[.55,.55,.8].map((c,i)=>c*(1-.5*warm)+[.9,.78,.68][i]*warm):[1,1,1]
 const left=X-Math.floor(W/2),top=Y-H+1-lift
 for(let y=0;y<H;y++)for(let x=0;x<W;x++){
  const i=lying?4*((flip?W-1-x:x)*w+(w-1-y)):4*(y*w+(flip?w-1-x:x))
  if(!data[i+3])continue
  const px=left+x,py=top+y
  if(px>=0&&px<STAGE.wide&&py>=0&&py<STAGE.tall&&ground[py*STAGE.wide+px]>foot+(H-1-y)*.41+4)continue
  const o=4*(y*W+x);for(let c=0;c<3;c++)page.data[o+c]=data[i+c]*light[c];page.data[o+3]=255
 }
 spare.putImageData(page,0,0)
 ctx.fillStyle='#0b0e1755';ctx.beginPath();ctx.ellipse(X,Y,lying?W*.42:Math.min(13,W*.36),lying?5:4,0,0,7);ctx.fill()
 ctx.drawImage(stageSpare,left,top)
 return [X,Y-lift,H]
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
// Walk along the way at an even speed. Returns whether they are still walking.
function along(one,now){
 if(!one.way.length)return false
 one.left??=now;one.from??=one.at
 const [a,b]=[one.from,one.way[0]],[ax,ay]=onStage(a),[bx,by]=onStage(b)
 const t=still.matches?1:(now-one.left)/Math.max(1,Math.hypot(bx-ax,2*(by-ay))*22)
 if(Math.abs(bx-ax)>1)one.flip=bx<ax
 if(bx!==ax||by!==ay)one.row=facing(a,b)
 if(t<1){one.at=[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t];return true}
 one.at=b;one.way.shift();one.from=null;one.left=null
 return along(one,now)
}
function paintCamper(ctx,name,one,now){
 const plain=art[name];if(!plain?.naturalWidth)return
 const time=still.matches?0:now+one.slot*700,walks=one.walks,doing=walks?'walk':one.kind,sits=SITTING.includes(doing)||HIDING.includes(doing)&&!!one.person.activity?.target,asleep=doing==='sleep'
 const strikes=!still.matches&&BUSY.includes(doing)&&Math.sin(time/260)>.3
 const pose=asleep?'-rest':walks?'-walk-'+(1+Math.floor(time/120)%4):sits?'-sit':strikes?'-walk-3':!still.matches&&time%3900<130?'-rest':''
 let image=art[name+pose]?.naturalWidth?art[name+pose]:plain
 // Between two walks they face the fire, and in an attack the way the attackers come from.
 let flip=walks?one.flip:view.foes?false:one.at[0]-one.at[1]>0
 if(STAGE_ART[name]){
  const row=walks?one.row??0:sits||asleep?(flip?7:1):facing(one.at,view.foes?PACK[0]:HEARTH)
  const column=walks?Math.floor(time/TURN.step)%8:sits?TURN.sit:asleep||pose==='-rest'?TURN.blink:strikes?0:TURN.stand[row]
  image=turnedArt(name,row,column,asleep);flip=false
 }
 const breath=!walks&&!asleep&&!strikes&&!still.matches&&Math.sin(time/600)>.4?1:0
 // The frightened tremble.
 const shake=!walks&&sits&&HIDING.includes(doing)&&!still.matches&&Math.floor(time/90)%2?.25:0
 const [x,y,tall]=paintStanding(ctx,image,[one.at[0]+shake,one.at[1]-shake],{flip,lying:asleep,lift:sits&&name!=='ranger'?4:0})
 if(doing&&doing!=='walk'){ctx.save();ctx.translate(x,y-tall-54-breath);paintIcon(ctx,doing,0);ctx.restore()}
 paintSigns(ctx,one.person,doing,x,y,tall,time)
}
function paintStage(now){
 const ctx=painter,picture=STAGE_ART[view.night?'camp-night':'camp-day']
 ctx.setTransform(STAGE.zoom,0,0,STAGE.zoom,0,0);ctx.imageSmoothingEnabled=false;ctx.clearRect(0,0,STAGE.wide,STAGE.tall)
 if(!picture||!STAGE_ART['camp-depth'])return
 if(!ground)readGround()
 ctx.drawImage(picture,0,0)
 const drawn=[[HEARTH,()=>paintCampfire(ctx,still.matches?0:now)]]
 for(const name of PARTY){
  const one=campers[name];if(!one)continue
  one.walks=along(one,now)
  // Whoever has left disappears at the end of the path.
  if(one.leaves&&!one.walks){delete campers[name];continue}
  drawn.push([one.at,()=>paintCamper(ctx,name,one,now)])
 }
 if(view.foes)PACK.forEach((at,i)=>{
  const time=still.matches?0:now,image=art[view.foes+(view.foes==='bandit'?'-walk-'+(1+Math.floor(time/140+i)%4):'')]||art[view.foes]
  if(!image?.naturalWidth)return
  const come=still.matches?0:Math.max(0,1-(now-(view.stageSince??=now))/1600),spot=[at[0]+come*16+Math.sin(time/300+i*2)*1.5,at[1]+come*10]
  drawn.push([spot,()=>paintStanding(ctx,image,spot,{flip:true})])
 })
 for(const [,paint] of drawn.sort((a,b)=>a[0][0]+a[0][1]-b[0][0]-b[0][1]))paint()
 paintBars(ctx)
 if(view.weather==='storm'){
  // Rain only where the stage is.
  ctx.globalCompositeOperation='source-atop';ctx.fillStyle='#16203a66';ctx.fillRect(0,0,STAGE.wide,STAGE.tall)
  const fall=still.matches?0:now
  for(let i=0;i<420;i++){const y=(i*37+fall*.17)%STAGE.tall,x=(i*73+900-y*.35)%STAGE.wide;ctx.fillStyle=i%4?'#a9c3e688':'#d5e4f5bb';ctx.fillRect(Math.round(x),Math.round(y),1,i%4?6:9)}
  ctx.globalCompositeOperation='source-over'
 }
 if(view.night&&!view.weather)for(let i=0;i<16;i++){ctx.globalAlpha=still.matches?.6:Math.max(0,Math.sin(now/800+i*1.7));ctx.fillStyle='#d9f28a';ctx.fillRect(Math.round(75+chance(i)*440+Math.sin(now/1700+i)*8),Math.round(225+chance(i+9)*150+Math.cos(now/1300+i)*5),1,1)}
 ctx.globalAlpha=1
}
// Bring everyone who is at the camp in, and let the others walk out.
function showCamp(state,first){
 for(const person of state.characters){
  const name=person.name.toLowerCase(),slot=PARTY.indexOf(name),here=person.location==='camp',one=campers[name],way=[...ENTRY,...SEATS[name]],seat=way.at(-1)
  if(here&&!one)campers[name]=first||still.matches?{at:seat,way:[]}:{at:way[0],way:way.slice(1)}
  else if(here&&one.leaves)Object.assign(one,{leaves:false,way:[seat],from:null,left:null})
  else if(!here&&one&&!one.leaves){
   if(first||still.matches)delete campers[name]
   else Object.assign(one,{leaves:true,way:way.slice(0,-1).reverse(),from:null,left:null})
  }
  if(campers[name])Object.assign(campers[name],{slot,person,kind:person.activity?.kind})
 }
 for(const person of state.characters){
  const name=person.name.toLowerCase(),one=campers[name],{kind,target}=person.activity||{},other=target?.toLowerCase()
  if(!one||one.leaves)continue
  const behind=HIDING.includes(kind)&&campers[other]&&!campers[other].leaves?other:null
  if(behind===(one.behind||null))continue
  one.behind=behind
  const spot=behind?cover(behind,state.attack==='raid'):SEATS[name].at(-1)
  if(first||still.matches)Object.assign(one,{at:spot,way:[]})
  else Object.assign(one,{way:[spot],from:null,left:null})
 }
}
