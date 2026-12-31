// Places far away, weather, lights and small signs around the characters, all drawn with code for town.js.
// Every spark is worked out from the time alone, so nothing has to be kept between two pictures.
const FAR_AWAY={'old mine':[111,96],ruins:[249,96],'old road':[327,127]}
const SIGNS={
 heart:[' r r ','rrrrr','rrrrr',' rrr ','  r  '],cross:[' l ','lll',' l '],star:['  g  ',' gwg ','gwwwg',' gwg ','  g  '],spark:[' g ','gwg',' g '],
 z:['www','  w',' w ','www'],coin:[' gg ','gwgg','gggo',' oo '],leaf:['  l','ll ','ld '],note:[' pp',' p ',' p ','pp ','pp '],page:['www','wbw','www'],
 drop:[' r ','rrr','rrr'],bubble:[' kkk ','klwlk','klllk','klldk',' kkk '],steam:['w ',' w','w '],dust:['ss','ss'],mark:['g','g','g',' ','g'],
 cloud:['   sss   ',' sssssss ','sssssssss',' ddddddd '],talk:[' wwwwwww ','wwwwwwwww','wbwwbwwbw','wwwwwwwww',' wwwwwww ','  ww     ','  w      '],
}
const INKS={r:'#e8505b',l:'#94cf67',d:'#5a8f5f',g:'#ffbe54',o:'#c77f2f',w:'#fff5cf',s:'#a9a3ad',p:'#c9a2ff',b:'#4d5a86'}
function sign(ctx,name,x,y,inks=INKS){
 SIGNS[name].forEach((row,j)=>[...row].forEach((n,i)=>{if(inks[n]){ctx.fillStyle=inks[n];ctx.fillRect(Math.round(x)+i,Math.round(y)+j,1,1)}}))
}
// Small signs that rise (or fall, or fly apart) and fade, over and over.
function drift(ctx,now,name,x,y,{n=3,life=1800,rise=14,wide=16,side=0,inks}={}){
 for(let i=0;i<n;i++){
  const at=now/life+i/n,t=at%1,turn=Math.floor(at)*7+i
  ctx.globalAlpha=Math.min(1,4*t,2-2*t)
  sign(ctx,name,x+(chance(turn)-.5)*wide+side*t,y-rise*t,inks)
 }
 ctx.globalAlpha=1
}
// What they are doing. Each gets the feet (x,y), the height of the drawing and, for someone with a move of their own, whether it strikes now.
const DOING={
 walk:(c,t,x,y)=>drift(c,t,'dust',x-1,y-1,{n:3,life:700,rise:4,wide:10}),
 sleep:(c,t,x,y,h)=>drift(c,t,'z',x+9,y-h,{n:3,life:2600,rise:16,wide:3,side:9}),
 rest:(c,t,x,y,h)=>drift(c,t,'steam',x+9,y-h*.45,{n:2,life:2200,rise:9,wide:3}),
 study:(c,t,x,y,h)=>{drift(c,t,'page',x-1,y-h*.6,{n:2,life:2600,rise:16,wide:32});drift(c,t,'spark',x-1,y-h*.4,{n:3,life:2000,rise:20,wide:34,inks:{g:'#8fc7ff',w:'#fff5cf'}})},
 train:(c,t,x,y,h,hit)=>{if(hit??Math.sin(t/260)>.3){const turn=Math.floor(t/1634);sign(c,'star',x+15,y-h*(.35+.35*chance(turn)));sign(c,'spark',x+20,y-h*(.3+.5*chance(turn+9)))}drift(c,t,'dust',x,y-1,{n:2,life:900,rise:4,wide:18})},
 work:(c,t,x,y,h)=>drift(c,t,'coin',x-2,y-h*.6,{n:2,life:1900,rise:20,wide:28}),
 gather:(c,t,x,y,h)=>drift(c,t,'leaf',x,y-h*.8,{n:5,life:2400,rise:-h*.7,wide:38,side:-6}),
 eat:(c,t,x,y,h)=>drift(c,t,'steam',x-1,y-h*.4,{n:3,life:1800,rise:11,wide:12}),
 tended:(c,t,x,y,h)=>{glow(c,x,y-h*.4,22,'#94cf67',.3+.2*Math.sin(t/500));drift(c,t,'cross',x-1,y-h*.3,{n:5,life:1800,rise:28,wide:28})},
 tend:(c,t,x,y,h)=>drift(c,t,'cross',x-1,y-h*.4,{n:2,life:1800,rise:18,wide:24}),
 comforted:(c,t,x,y,h)=>drift(c,t,'heart',x-2,y-h*.6,{n:3,life:2200,rise:24,wide:38,inks:{r:'#ff7d95'}}),
 'attend festival':(c,t,x,y,h)=>drift(c,t,'note',x-1,y-h*.6,{n:3,life:2100,rise:24,wide:34}),
 'buy food':(c,t,x,y,h)=>drift(c,t,'coin',x+8,y-h*.4,{n:2,life:1500,rise:-10,wide:4,side:9}),
 'call out':(c,t,x,y,h)=>{c.strokeStyle='#fff5cf';for(let i=0;i<3;i++){const s=(t/1500+i/3)%1;c.globalAlpha=1-s;for(const a of [-.6,2.54]){c.beginPath();c.arc(x,y-h*.7,8+s*16,a,a+1.2);c.stroke()}}c.globalAlpha=1},
 defend:(c,t,x,y,h,hit)=>{
  const s=hit===undefined?t%900/900:hit?.45:1,side=x<180?-1:1
  if(s<.45){c.globalAlpha=1-s*2;c.strokeStyle='#fff5cf';c.lineWidth=2;c.beginPath();c.arc(x+side*6,y-h*.45,17,side<0?2.2+s:-1+s,side<0?4+s:.8+s);c.stroke();c.lineWidth=1;c.globalAlpha=1}
  if(s>.2&&s<.6)for(let i=0;i<6;i++){c.fillStyle=i%2?'#ffbe54':'#fff5cf';c.fillRect(Math.round(x+side*(20+(s-.2)*30*chance(i))),Math.round(y-h*.45+(chance(i+5)-.5)*44*(s+.2)),1,1)}
 },
 hide:(c,t,x,y,h)=>{if(t%2400<1600)sign(c,'mark',x,y-h-9)},
 quest:(c,t,x,y,h,hit)=>{if(hit??Math.sin(t/260)>.3)sign(c,'spark',x+7,y-h*.5);drift(c,t,'dust',x,y-1,{n:2,life:900,rise:3,wide:10})},
}
Object.assign(DOING,{forage:DOING.gather,dine:DOING.eat,fed:DOING.eat,bought:DOING.eat,nursed:DOING.tended,'take medicine':DOING.tended,'drink potion':DOING.tended,nurse:DOING.tend,comfort:DOING.comforted,flee:DOING.walk,'hide behind':DOING.hide,
 'buy medicine':DOING['buy food'],'buy potion':DOING['buy food'],'buy bandages':DOING['buy food'],'buy trinket':DOING['buy food'],buy:DOING['buy food'],feed:DOING.eat,'prepare defenses':DOING.train,'repair bridge':DOING.train,attempt:DOING.train})
// Health above the head, only while it matters: when hurt, in an attack, or drinking a potion.
// The bars wait until everyone is painted, so nobody stands in front of one.
const bars=[]
function paintBars(ctx){for(const bar of bars.splice(0))paintHealth(ctx,...bar)}
function paintHealth(ctx,health,x,y){
 const wide=20,left=Math.round(x)-wide/2,top=Math.round(y)-2,full=health>0?Math.max(1,Math.round(health/100*(wide-2))):0
 ctx.fillStyle='#171526';ctx.fillRect(left,top,wide,4)
 ctx.fillStyle='#4a4458';ctx.fillRect(left+1,top+1,wide-2,2)
 const [light,dark]=health>60?['#9be05a','#5fa23c']:health>30?['#ffce54','#c77f2f']:['#ff6b6b','#b02f3f']
 ctx.fillStyle=light;ctx.fillRect(left+1,top+1,full,1);ctx.fillStyle=dark;ctx.fillRect(left+1,top+2,full,1)
}
// How they are, whatever they do: sick, badly hurt, grieving. Then whether they are in a chat.
function paintSigns(ctx,person,doing,x,y,tall,now,hit){
 DOING[doing]?.(ctx,now,x,y,tall,hit)
 if(person.health<100||view.foes||person.activity?.kind==='drink potion')bars.push([person.health,x,y-tall])
 if(person.illness)drift(ctx,now,'bubble',x-1,y-tall*.92,{n:5,life:2300,rise:16,wide:30,inks:{k:'#2c4a2c',l:'#9be05a',w:'#f4ffd8',d:'#5fa23c'}})
 if(person.health<40)drift(ctx,now,'drop',x-1,y-tall*.5,{n:2,life:1700,rise:-tall*.4,wide:20})
 if(doing==='walk')return
 if(person.grief){
  sign(ctx,'cloud',x-21,y-tall-7,{s:'#8d93a8',d:'#5d6480'})
  for(let i=0;i<4;i++){ctx.fillStyle='#8fb8e6';ctx.fillRect(Math.round(x-19+i*2),Math.round(y-tall-2+(now/90+i*5)%9),1,2)}
 }
 if(person.chatting){
  const bx=x+7,by=y-tall-7
  sign(ctx,'talk',bx,by)
  // One dot after the other lights up, as if they were speaking.
  ctx.fillStyle='#e8505b';ctx.fillRect(Math.round(bx)+1+3*(Math.floor(now/350)%3),Math.round(by)+2,1,1)
 }
}
// The quest places and the notice board, once for each backdrop.
function paintFarAway(rect,night){
 const rock=night?['#23263a','#363a52','#50556f']:['#453f55','#635b72','#8d8397'],mix=(x,y,t)=>rock[Math.max(0,Math.min(2,Math.floor(t*2+threshold(x,y))))]
 // Old mine: a hill with a dark way in, held up by beams, and a cart on rails.
 for(let y=56;y<93;y++){const w=Math.floor(19*Math.sqrt((y-55)/38)+noise(y/3)*2);for(let x=111-w;x<=111+w;x++)rect(x,y,1,1,Math.abs(x-111)===w?'#171526':mix(x,y,.62-(x-111)/50+(noise(x/3,y/2)-.5)*1.1))}
 for(let i=0;i<14;i++)rect(100+i*1.7,57+Math.abs(i-6)*.8,2,1,i%3?'#3f6b4c':'#69955a')
 rect(102,71,18,22,'#171526');for(let y=74;y<92;y++)for(let x=105;x<117;x++)if(y<80&&threshold(x,y)<.3-(y-74)/20)rect(x,y,1,1,'#4a3350')
 rect(101,70,20,4,'#171526');rect(102,71,18,2,'#8a6546');rect(102,71,18,1,'#b98a5f')
 for(const x of [102,117]){rect(x,74,3,18,'#7a5a42');rect(x,74,1,18,'#a97f5b')}
 rect(111,74,1,3,'#8a8fa3');rect(110,77,3,4,'#c77f2f');rect(111,78,1,2,'#fff1bd')
 for(let i=0;i<5;i++)rect(104+i*5,93,3,1,'#6b4630');rect(103,92,30,1,'#9aa0b5')
 rect(122,83,12,8,'#171526');rect(123,84,10,5,'#6d7286');rect(123,84,10,1,'#a4aabd');rect(125,81,6,2,'#e0a13c');rect(126,80,2,1,'#fff1bd');rect(129,81,1,1,'#fff1bd');for(const x of [124,130]){rect(x,90,3,3,'#171526');rect(x+1,91,1,1,'#a4aabd')}
 // Ruins: broken columns, a leaning arch and ivy.
 const stone=night?['#454a63','#666c88','#8f95ae']:['#6a6880','#918fa3','#c0bdc9']
 for(const [x,h] of [[232,18],[239,28],[255,28],[263,11]]){rect(x-1,92-h,7,h,'#171526');for(let y=92-h;y<91;y++)for(let i=0;i<5;i++)rect(x+i,y,1,1,stone[y%7===3?0:i===0?2:i>3?0:chance(x+i*5+y*11)>.8?2:1]);rect(x-2,90,9,3,'#171526');rect(x-1,90,7,2,stone[1]);rect(x-1,90,7,1,stone[2]);rect(x+chance(x)*3,92-h,2,1,stone[2])}
 rect(236,59,27,7,'#171526');for(let x=237;x<262;x++)for(let y=60;y<65;y++)if(x<248||x>250||y>61)rect(x,y,1,1,stone[(x+(y>62?4:0))%9===0||y===62?0:y===60?2:1]);rect(240,56,6,4,'#171526');rect(241,57,4,3,stone[1]);rect(241,57,4,1,stone[2])
 for(let i=0;i<34;i++)rect([239,254,232,258][i%4]+chance(i)*5,(i%4===3?60:64)+chance(i+20)*(i%4===3?6:25),1+i%2,1,i%3?'#3f6b4c':'#69955a')
 for(let i=0;i<8;i++){const x=229+i*5,y=93+chance(i)*3;rect(x,y,4,2,stone[0]);rect(x,y,3,1,stone[1+i%2])}
 // Old road: broken paving out of the picture, a milestone and a crooked signpost.
 for(let i=0;i<70;i++){const t=i/70,x=300+t*60,y=126-t*8+chance(i)*7;rect(x,y,5,3,'#2c2b3b');rect(x,y,4,2,stone[i%3?0:1]);rect(x,y,3,1,stone[i%4?1:2])}
 rect(310,111,7,12,'#171526');rect(311,112,5,10,stone[1]);rect(311,112,1,10,stone[2]);rect(312,111,3,1,stone[2]);rect(313,115,2,1,stone[0]);rect(312,117,3,1,stone[0])
 rect(351,100,4,22,'#171526');rect(352,101,2,20,'#7a5a42');rect(352,101,1,20,'#a97f5b')
 rect(343,103,14,6,'#171526');rect(344,104,12,4,'#8a5a3c');rect(344,104,12,1,'#b98a5f');rect(346,106,7,1,'#4b3335');rect(342,105,1,2,'#171526');rect(349,111,11,5,'#171526');rect(350,112,10,3,'#7a5a42');rect(350,112,10,1,'#a97f5b')
 // The board at the inn.
 for(const x of [341,355]){rect(x,78,3,16,'#171526');rect(x+1,78,1,15,'#8a6546')}
 rect(339,75,21,13,'#171526');for(let y=77;y<87;y++)for(let x=341;x<358;x++)rect(x,y,1,1,chance(x*3+y*7)>.6?'#8a5a3c':'#74492f');rect(339,73,21,3,'#7a3f38');rect(339,73,21,1,'#b8655a')
}
// Behind the characters: sky, smoke, birds, lights, and what a posted quest changes.
function paintAir(ctx,view,now){
 const calm=still.matches,clear=!view.weather
 if(clear&&view.night){
  for(let i=0;i<16;i++){ctx.globalAlpha=.5+.5*Math.sin(now/700+i*2);ctx.fillStyle='#ffffff';ctx.fillRect(Math.floor(chance(i)*360),Math.floor(chance(i+40)*30),1,1)}
  ctx.globalAlpha=1;glow(ctx,120,18,26,'#8f9fd8',.35)
  const s=now%11000/700
  if(!calm&&s<1){const x=60+chance(Math.floor(now/11000))*200;for(let i=0;i<9;i++){ctx.globalAlpha=(1-i/9)*(1-s);ctx.fillStyle='#fff5cf';ctx.fillRect(Math.round(x+s*50-i*2),Math.round(4+s*16-i*.6),2,1)}ctx.globalAlpha=1}
 }
 if(clear&&!view.night)for(let i=0;i<5;i++){
  const x=(now/70+i*11+chance(i)*8)%460-40,y=24+i%3*5+Math.sin(now/900+i)*2,up=Math.sin(now/130+i)>0?-1:1
  ctx.fillStyle='#2a2440';ctx.fillRect(Math.round(x),Math.round(y),1,1);ctx.fillRect(Math.round(x)-2,Math.round(y)+up,2,1);ctx.fillRect(Math.round(x)+1,Math.round(y)+up,2,1)
 }
 // Smoke from the inn, blown sideways in bad weather.
 for(let i=0;i<7;i++){const t=(now/5200+i/7)%1,s=2+t*5;ctx.globalAlpha=.4*(1-t);ctx.fillStyle='#c9c4d4';ctx.fillRect(Math.round(323+t*t*(clear?14:46)+Math.sin(t*9+i)*2),Math.round(27-t*22),Math.round(s),Math.round(s))}
 ctx.globalAlpha=1
 if(view.night){
  for(const [x,y] of [[36,63],[74,63],[277,65],[312,65],[172,70],[111,78]])glow(ctx,x+2,y,13,'#ffb44d',.4+.1*Math.sin(now/900+x))
  if(clear)for(let i=0;i<14;i++){ctx.globalAlpha=Math.max(0,Math.sin(now/800+i*1.7));ctx.fillStyle='#d9f28a';ctx.fillRect(Math.round(8+chance(i)*110+Math.sin(now/1700+i)*8),Math.round(118+chance(i+9)*66+Math.cos(now/1300+i)*5),1,1)}
  ctx.globalAlpha=1
 }
 if(view.festival&&view.weather!=='storm')for(let i=0;i<9;i++){const x=128+i*13,y=60+Math.sin(i/8*3.14)*5+Math.sin(now/800+i)*.8;glow(ctx,x+1,y+2,7,'#ffbe54',.5);ctx.fillStyle=i%2?'#e8505b':'#ffbe54';ctx.fillRect(x,Math.round(y),3,4)}
 if(view.quest?.phase==='open'){
  ctx.fillStyle='#fff5cf';ctx.fillRect(346,78,7,7);ctx.fillStyle='#4d5a86';for(const y of [79,81])ctx.fillRect(347,y,5,1);ctx.fillStyle='#e8505b';ctx.fillRect(349,83,1,1)
  sign(ctx,'mark',349,66+Math.round(Math.sin(now/350)))
 }
 if(view.quest?.phase==='out'){
  const [x,y]=FAR_AWAY[view.quest.place]||[180,98]
  glow(ctx,x,y-12,26,'#ffbe54',.25+.12*Math.sin(now/600))
  if(view.quest.place==='old mine')for(const i of [0,1]){ctx.fillStyle='#ff5a4a';const ex=106+i*7;if((now+i*900)%2600>140){ctx.fillRect(ex,82+i*3,1,1);ctx.fillRect(ex+2,82+i*3,1,1)}}
 }
}
// In front of everything: festival lights, wind, rain and lightning.
function paintSky(ctx,view,now){
 const calm=still.matches
 if(view.festival&&view.weather!=='storm'){
  for(let j=0;j<3;j++){
   const at=now/2600+j/3,t=at%1,turn=Math.floor(at)*3+j,x=110+chance(turn)*140,y=10+chance(turn+5)*18,c=['#ffbe54','#e8505b','#94cf67','#8fc7ff','#c9a2ff'][turn%5]
   if(t<.3){ctx.fillStyle='#fff5cf';ctx.fillRect(Math.round(x),Math.round(66-(66-y)*t/.3),1,3);continue}
   const s=(t-.3)/.7;ctx.globalAlpha=1-s;ctx.fillStyle=c
   for(let i=0;i<22;i++){const a=i/22*6.283,r=(i%2?15:9)*Math.sqrt(s);ctx.fillRect(Math.round(x+Math.cos(a)*r),Math.round(y+Math.sin(a)*r+s*s*7),1,1)}
   ctx.globalAlpha=1
  }
 }
 if(!view.weather)return
 for(let i=0;i<9;i++)puff(ctx,(now/(view.weather==='storm'?28:90)+i*53)%460-90,i*5%14-5,i%4,view.weather==='storm'?['#3d4866','#262f4a','#1a2138']:['#8f97b3','#666f8f','#4f5878'])
 if(view.weather!=='storm'){
  for(let i=0;i<6;i++){const t=(now/2600+i/6)%1;ctx.globalAlpha=.35*Math.sin(t*3.14);ctx.fillStyle='#d5deee';ctx.fillRect(Math.round(t*400-30),30+i*27,18,1);ctx.globalAlpha=1}
  return
 }
 const fall=calm?0:now
 for(let i=0;i<170;i++){const y=(i*37+fall*.085)%200,x=(i*73+400-y*.35)%360;ctx.fillStyle=i%4?'#a9c3e677':'#d5e4f5aa';ctx.fillRect(Math.round(x),Math.round(y),1,i%4?5:7)}
 for(let i=0;i<34;i++){const at=now/480+i/34,t=at%1,turn=Math.floor(at)*34+i,x=chance(turn)*360,y=96+chance(turn+.5)*100,r=1+t*3;ctx.globalAlpha=.6*(1-t);ctx.fillStyle='#bcd2ee';ctx.fillRect(Math.round(x-r),Math.round(y),1,1);ctx.fillRect(Math.round(x+r),Math.round(y),1,1);ctx.fillRect(Math.round(x),Math.round(y-2*t),1,1)}
 ctx.globalAlpha=1
 // One bolt about every eight seconds, with a single soft light that fades. No flicker.
 const s=now%8000/700,turn=Math.floor(now/8000)
 if(calm||s>1)return
 ctx.fillStyle='#dfe8ff';ctx.globalAlpha=.22*(1-s);ctx.fillRect(0,0,360,200);ctx.globalAlpha=1-s
 let x=60+chance(turn)*240
 for(let y=6;y<70;y+=5){const next=x+(chance(turn*31+y)-.5)*12;for(let i=0;i<5;i++)ctx.fillRect(Math.round(x+(next-x)*i/5),y+i,y<36?2:1,1);x=next}
 ctx.globalAlpha=1
}
