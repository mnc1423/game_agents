// The background, drawn one dot at a time: 360 by 200 dots, enlarged without smoothing. Used by town.js.
const BAYER=[0,8,2,10,12,4,14,6,3,11,1,9,15,7,13,5]
const threshold=(x,y)=>(BAYER[(y&3)*4+(x&3)]+.5)/16
const chance=n=>{const s=Math.sin(n*127.1+31.7)*43758.5453;return s-Math.floor(s)}
// Smooth random hills between 0 and 1, for one or two directions.
function noise(x,y=0){
 const i=Math.floor(x),j=Math.floor(y),u=x-i,v=y-j,a=u*u*(3-2*u),b=v*v*(3-2*v),at=(p,q)=>chance(p*3.7+q*91.3)
 return (at(i,j)*(1-a)+at(i+1,j)*a)*(1-b)+(at(i,j+1)*(1-a)+at(i+1,j+1)*a)*b
}
// Soft light made of dots in four strengths. Kept, because the same lights are needed for every picture.
const lights={}
function glow(ctx,x,y,r,color,strength=1,flat=1){
 const key=[r,color,flat].join(),high=Math.ceil(r*flat)
 if(!lights[key]){
  const c=lights[key]=document.createElement('canvas');c.width=2*r;c.height=2*high
  const g=c.getContext('2d');g.fillStyle=color
  for(let j=0;j<2*high;j++)for(let i=0;i<2*r;i++){
   const a=Math.floor((1-Math.hypot((i+.5-r)/r,(j+.5-high)/high))*4+threshold(i,j))/4
   if(a>0){g.globalAlpha=Math.min(1,a);g.fillRect(i,j,1,1)}
  }
 }
 ctx.globalAlpha=Math.max(0,strength);ctx.drawImage(lights[key],Math.round(x)-r,Math.round(y)-high);ctx.globalAlpha=1
}
const puffs={}
function puff(ctx,x,y,kind,colors){
 const key=kind+colors
 if(!puffs[key]){
  const c=puffs[key]=document.createElement('canvas');c.width=80;c.height=20
  const g=c.getContext('2d'),balls=[0,1,2,3,4,5].map(i=>[12+i*11+chance(kind*9+i)*4,13-chance(kind*5+i)*3*(i%5?1:0),4+chance(kind*3+i)*(i>0&&i<5?5:1)])
  for(let j=0;j<16;j++)for(let i=0;i<80;i++){
   if(!balls.some(([a,b,r])=>Math.hypot(i-a,(j-b)*1.25)<r))continue
   const lit=balls.some(([a,b,r])=>Math.hypot(i-a+1.5,(j-b)*1.25+2)>r-1&&Math.hypot(i-a,(j-b)*1.25)<r&&j<b)
   g.fillStyle=colors[lit?0:j/16+threshold(i,j)*.35>.85?2:1];g.fillRect(i,j,1,1)
  }
 }
 ctx.drawImage(puffs[key],Math.round(x),Math.round(y))
}
function paintBackdrop(night,weather,festival){
 const small=document.createElement('canvas');small.width=360;small.height=200
 const ctx=small.getContext('2d')
 let seed=31
 const rand=n=>Math.floor((seed=seed*16807%2147483647)/2147483647*n)
 const rect=(x,y,w,h,c)=>{ctx.fillStyle=c;ctx.fillRect(Math.floor(x),Math.floor(y),w,h)}
 const dot=(x,y,c)=>rect(x,y,1,1,c)
 const shade=(x,y,t,colors)=>{const v=Math.max(0,Math.min(.999,t))*(colors.length-1),i=Math.floor(v);return colors[v-i>threshold(x,y)?i+1:i]}
 const DARK='#171526'
 // Sky: bands of color that mix dot by dot.
 const sky=night?['#0d1230','#141c42','#1e2a57','#2d3a6b','#434a7d']:['#3a3f7a','#5a4b8c','#84569a','#b56a97','#e08488','#f9a981']
 for(let y=0;y<92;y++)for(let x=0;x<360;x++)dot(x,y,shade(x,y,y/74,sky))
 for(let i=0;i<70;i++){const x=rand(360),y=rand(34);dot(x,y,night?'#cfd8ff':'#c9b2dd');if(night&&i%11===0){dot(x-1,y,'#7d89c4');dot(x+1,y,'#7d89c4');dot(x,y-1,'#7d89c4');dot(x,y+1,'#7d89c4')}}
 glow(ctx,120,18,30,night?'#7f92d8':'#ffc78a',.5)
 for(let j=-10;j<=10;j++)for(let i=-10;i<=10;i++)if(i*i+j*j<105)dot(120+i,18+j,shade(i+20,j+20,.75-(i+j)/34,night?['#8f9fd0','#c3d0f2','#eaf0ff']:['#f2a765','#ffd68c','#fff0be']))
 for(const [x,y,w] of [[115,14,3],[122,20,4],[118,23,2],[125,13,2]]){rect(x,y,w,Math.max(1,w-1),night?'#a9b8e2':'#f6c47c');rect(x,y+w-1,w,1,night?'#d8e2fb':'#ffe3a4')}
 if(!weather)for(const [x,y,k] of [[8,22,1],[176,8,2],[268,24,3],[214,30,4]])puff(ctx,x,y,k,night?['#4d5a8f','#2c3767','#232d58']:['#ffc6a3','#c9799a','#9a5f97'])
 // Three rows of mountains. The sides toward the light are brighter, and the farthest have snow.
 const ranges=night?[['#2a3160','#38407a','#525c9c','#c3cdf0'],['#1f2750','#2a3463','#38447a'],['#19213f','#212b4c','#2b3759']]:[['#6d4d80','#8a5d8e','#b57a9c','#ffe1cf'],['#4d416f','#5f4d7e','#7a5d8b'],['#333659','#3f4168','#514e76']]
 const ridge=(j,x)=>[64-34*noise(x/34+3)-9*noise(x/8),72-24*noise(x/26+40)-6*noise(x/6),82-15*noise(x/19+80)-4*noise(x/4)][j]
 for(let j=0;j<3;j++)for(let x=0;x<360;x++){
  const top=Math.floor(ridge(j,x)),slope=ridge(j,x+3)-ridge(j,x-3)
  for(let y=top;y<92;y++){
   const deep=y-top,lit=.45-slope*.09+(noise(x/5+j*20,y/4)-.5)*.9-deep/60
   dot(x,y,j===0&&deep<6+4*noise(x/2)-(top-28)*.5?(slope<1.5?ranges[0][3]:ranges[0][2]):deep===0?ranges[j][2]:shade(x,y,lit,ranges[j].slice(0,3)))
  }
 }
 // A fir tree: hanging branches in layers, bright on the left and dark underneath.
 const fir=(x,base,h,c)=>{
  rect(x-1,base-3,3,4,'#3b2a2c');dot(x-1,base-3,'#5d4238')
  const layers=Math.max(3,Math.round(h/8)),step=(h-3)/layers
  for(let k=layers-1;k>=0;k--)for(let i=0;i<step*1.6;i++){
   const y=Math.floor(base-h+k*step+i),w=Math.floor((i+1)*(.3+.16*k/layers*2)+k*.9)
   if(y>base-2)continue
   for(let a=-w;a<=w;a++){
    if(Math.abs(a)===w&&(y+k+a)%3===0)continue
    const t=.62-a/(w+1)*.45-i/(step*1.6)*.55+(chance(x+a*7+y*13)-.5)*.35
    dot(x+a,y,Math.abs(a)===w&&a>0||i>step*1.4?c[0]:shade(x+a,y,t,c))
   }
  }
  dot(x,base-h-1,c[2])
 }
 const far=night?['#121a36','#1a2445','#243257']:['#232a48','#2f3757','#444a6b']
 for(let x=2;x<360;x+=6)fir(x+rand(3),90,rand(13)+13,far)
 // Meadow: patches of grass, tufts, flowers and stones.
 const grass=night?['#131c2c','#18253a','#1f3142','#28404c']:['#263243','#2f4350','#3a5658','#4b6c60']
 for(let y=88;y<200;y++)for(let x=0;x<360;x++)dot(x,y,shade(x,y,.2+noise(x/22,y/9)*.55+noise(x/4+50,y/3)*.25-(y<91?.3:0),grass))
 const road=night?['#2a2734','#36313d','#454049']:['#4c404c','#64545a','#7d6a68']
 for(const [n,[x,y]] of Object.values(SPOTS).entries()){
  const far=Math.hypot(180-x,186-y)
  for(let i=0;i<=far;i++){
   const t=i/far,bend=Math.sin(t*3.14)*Math.sin(t*7+n)*5,flat=Math.abs(186-y)<9,cx=x+(180-x)*t+(flat?0:bend),cy=y+(186-y)*t+(flat?bend*.4:0),w=flat?1:6+Math.floor(noise(i/5,n*9)*3)
   for(let a=-w;a<=w;a++)for(let b=flat?-3:0;b<(flat?3:2);b++){
    const px=Math.floor(cx+a),py=Math.floor(cy+b)
    if(!flat&&Math.abs(a)>=w-1&&chance(px*3+py*17)<.5)continue
    dot(px,py,!flat&&Math.abs(a)===w?road[0]:shade(px,py,.3+noise(px/5,py/3)*.7,road))
   }
   if(rand(9)===0){const a=rand(9)-4;rect(cx+a,cy,2,1,night?'#5f5a66':'#a08c86');rect(cx+a,cy+1,2,1,road[0])}
  }
 }
 const tuft=(x,y)=>{dot(x,y,grass[3]);dot(x-1,y-1,grass[3]);dot(x+1,y-1,night?'#35545a':'#66896f');dot(x+1,y-2,night?'#35545a':'#66896f');dot(x-2,y-2,grass[2]);dot(x,y+1,grass[0])}
 for(let i=0;i<190;i++){
  const x=rand(356)+2,y=rand(100)+97
  if(x>164&&x<196)continue
  if(i%7===0){dot(x,y,grass[3]);dot(x,y+1,grass[3]);dot(x,y-1,['#f2d98b','#e58a94','#cbb4f0','#fff5cf'][rand(4)]);dot(x+1,y+1,grass[2])}
  else if(i%13===0){rect(x,y,4,2,'#6f7185');rect(x+1,y-1,2,1,'#9a9cad');dot(x,y,'#8b8d9f');rect(x,y+2,4,1,grass[0])}
  else tuft(x,y)
 }
 const lit=night?['#ffb44d','#ffd985','#fff1bd']:['#54789a','#7fa9c4','#c5e2ec']
 const pane=(x,y,w=6,h=7)=>{rect(x-1,y-1,w+2,h+2,DARK);rect(x-1,y-1,w+2,1,'#7a5a42');rect(x-1,y+h,w+2,1,'#a07a58');for(let j=0;j<h;j++)for(let i=0;i<w;i++)dot(x+i,y+j,shade(x+i,y+j,1-(i+j)/(w+h)*1.1,lit));rect(x+Math.floor(w/2),y,1,h,'#4b3335');rect(x,y+Math.floor(h/2),w,1,'#4b3335')}
 const door=(x,y,w,h)=>{rect(x-1,y-h-1,w+2,h+1,DARK);for(let j=0;j<h;j++)for(let i=0;i<w;i++)if(j||i&&i<w-1)dot(x+i,y-h+j,i%3===2?'#3d2529':(i+j*3)%7?'#6b4336':'#7d5140');rect(x,y-h+3,w,1,'#8a8fa3');rect(x+w-2,y-Math.floor(h/2),1,2,'#ffbe54');rect(x-2,y,w+4,1,'#8d8796');rect(x-3,y+1,w+6,1,'#6d687a')}
 const roof=(x,y,w,rows,c)=>{
  for(let i=0;i<rows;i++){
   const row=Math.floor(i/3),left=x+i,wide=w-2*i
   for(let a=0;a<wide;a++){
    const edge=a===0||a===wide-1,joint=(a+left+(row%2)*3)%6===0
    dot(left+a,y-i,edge?DARK:i%3===0?c[0]:joint?c[0]:i%3===2&&chance(Math.floor((a+left+row%2*3)/6)+row*31)>.5?c[2]:shade(left+a,y-i,.75-a/wide*.5,c))
   }
  }
  rect(x+rows,y-rows,w-2*rows,1,DARK);rect(x+rows+1,y-rows+1,w-2*rows-2,1,c[2]);rect(x,y+1,w,1,DARK)
 }
 const house=(x,w,h,wall,tiles,kind,base=90)=>{
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){
   const y=base-h+j;let t=.7-i/w*.45-(j<4?.45:0)+(chance(i*3+j*57)-.5)*.2,c
   if(kind==='brick'){const r=Math.floor(j/4);if(j%4===3||(i+r%2*4)%8===7)c=wall[0];else t+=(chance(Math.floor((i+r%2*4)/8)+r*19)-.5)*.6}
   if(kind==='plank'&&j%4===3)c=wall[0]
   dot(x+i,y,c||shade(x+i,y,t,wall))
  }
  rect(x-1,base-h,1,h,DARK);rect(x+w,base-h,1,h,DARK)
  for(let i=0;i<w;i+=4){rect(x+i,base-3,4,3,i%8?'#5d5a6d':'#716d80');rect(x+i,base-3,3,1,'#8d8a9b')}
  roof(x-4,base-h-1,w+8,Math.floor(w*.36),tiles)
 }
 const crate=(x,y,c='#c98a4b')=>{rect(x,y-7,8,7,DARK);rect(x+1,y-6,6,5,c);rect(x+1,y-4,6,1,'#6b4630');dot(x+1,y-6,'#efc07a')}
 const barrel=(x,y)=>{rect(x,y-9,7,9,DARK);rect(x+1,y-8,5,7,'#74432f');rect(x+1,y-8,2,7,'#985f40');rect(x+5,y-8,1,7,'#4b2c24');rect(x,y-6,7,1,'#8a8fa3');rect(x,y-3,7,1,'#8a8fa3')}
 const ivy=(x,y,n)=>{for(let i=0;i<n;i++){const a=chance(x+i)*5,b=i*.8;dot(x+a,y+b,i%3?'#3f6b4c':'#69955a')}}
 // Library: stone blocks, columns, wide steps and a book over the door.
 house(22,68,38,['#5d607d','#7d809c','#a3a7bf'],['#2c3763','#435289','#6b7fb5'],'brick')
 pane(36,59);pane(71,59);door(52,90,8,15)
 for(const x of [25,42,66,83]){for(let y=54;y<88;y++){dot(x,y,'#e6e6f0');dot(x+1,y,'#c9cbdc');dot(x+2,y,'#c9cbdc');dot(x+3,y,y%3?'#8f92ad':'#7d809c')}rect(x-1,53,6,2,'#e6e6f0');rect(x-1,55,6,1,'#7d809c');rect(x-1,87,6,3,'#b4b6ca')}
 rect(46,91,20,1,'#a3a7bf');rect(44,92,24,2,'#7d809c');rect(44,94,24,1,'#4b4d68')
 rect(47,39,18,9,DARK);rect(48,40,7,7,'#fff5cf');rect(57,40,7,7,'#fff5cf');rect(55,40,2,8,'#9c3f3b');for(const y of [41,43,45]){rect(49,y,5,1,'#b9a98f');rect(58,y,5,1,'#b9a98f')}
 ivy(22,56,30);ivy(26,54,12)
 // Town: three houses, two stalls full of goods, crates and flower boxes.
 house(132,26,28,['#80523f','#b07a5a','#dba67c'],['#5f2934','#94434a','#cc6d62'],'plank')
 house(163,30,34,['#6f665f','#a0917f','#cbbda2'],['#2d4a40','#4a7059','#79a077'],'brick')
 house(199,26,27,['#7a4b48','#ae7568','#d99f88'],['#3b3059','#5e4d82','#8f79b3'],'plank')
 for(const [x,y] of [[137,67],[148,67],[204,68],[215,68]])pane(x,y)
 pane(168,61,7,8);pane(182,61,7,8);door(174,90,8,14)
 for(const x of [167,181]){rect(x,71,9,2,'#6b4630');for(let i=0;i<9;i+=2)dot(x+i,70,['#e8505b','#ffbe54','#e58a94'][i%3]);for(let i=1;i<9;i+=2)dot(x+i,70,'#69955a')}
 for(const [x,c,d] of [[138,'#d9534a','#9c3340'],[198,'#e0a13c','#a86a2c']]){
  rect(x,80,26,12,'#3a2430');rect(x,79,1,14,'#6b4630');rect(x+25,79,1,14,'#6b4630')
  for(let i=0;i<9;i++)rect(x+1+i*2.8,85-i%2,2,2,['#e8505b','#94cf67','#ffbe54'][i%3])
  rect(x-1,87,28,6,DARK);for(let i=0;i<26;i++)rect(x+i,88,1,4,i%5===4?'#5a3b2b':i%5?'#8a5a3c':'#a97149')
  for(let i=0;i<28;i++){const red=Math.floor(i/4)%2;rect(x-1+i,76,1,5,red?c:'#fff5cf');dot(x-1+i,76,red?'#f0897a':'#ffffff');if(i%4&&i%4<3)dot(x-1+i,81,red?d:'#cdbf9f');dot(x-1+i,80,red?d:'#cdbf9f')}
 }
 crate(167,95);crate(189,94,'#a97149');for(let i=0;i<5;i++)dot(168+i,88,i%2?'#e8505b':'#94cf67')
 if(festival)for(let i=0;i<30;i++){const x=126+i*3.7,y=50+5-Math.abs(i%10-5);rect(x-1,y-1,4,1,'#5a3b2b');const c=['#ffbe54','#d9534a','#94cf67','#7fb3e6'][i%4];rect(x,y,3,2,c);dot(x+1,y+2,c)}
 // Inn: timber frame, brick chimney, a mug on the sign and barrels by the wall.
 rect(321,29,8,20,DARK);for(let j=0;j<18;j++)for(let i=0;i<6;i++)dot(322+i,31+j,j%3===2||(i+Math.floor(j/3)%2*2)%4===3?'#4b3c48':i<2?'#a37a78':'#7d5b61');rect(320,28,10,2,'#8d8796')
 house(272,64,34,['#a07b57','#cfae80','#efd6a4'],['#54262c','#8a433c','#c2715a'],'plaster')
 for(let i=0;i<5;i++){rect(272+i*15,56,3,32,'#6b4630');rect(272+i*15,56,1,32,'#93644a')}
 rect(272,56,64,2,'#6b4630');rect(272,72,64,2,'#6b4630');rect(272,72,64,1,'#93644a')
 for(let i=0;i<13;i++){dot(275+i,87-i,'#6b4630');dot(276+i,87-i,'#6b4630');dot(332-i,87-i,'#6b4630');dot(333-i,87-i,'#6b4630')}
 pane(278,61,6,8);pane(293,61,6,8);pane(308,61,6,8);pane(323,61,6,8);door(300,90,9,14)
 rect(336,60,12,1,'#5a3b2b');rect(338,62,9,9,DARK);rect(339,63,7,7,'#8a5a3c');rect(340,64,4,5,'#ffbe54');rect(340,64,4,1,'#fff5cf');dot(344,66,'#ffbe54')
 barrel(275,93);barrel(283,94)
 paintFarAway(rect,night)
 // Forest: bigger trees in front, bushes, a stump and mushrooms.
 const near=night?['#0e1a2a','#16293a','#1f3b48','#2d5558']:['#15292f','#1f4040','#2f5b4e','#4f8260']
 for(const [x,y,h] of [[20,124,38],[52,126,34],[73,131,30],[4,134,48],[93,141,28],[34,140,30],[6,164,42]]){ctx.globalAlpha=.4;rect(x-8,y,17,2,'#0b0e17');ctx.globalAlpha=1;fir(x,y,h,near)}
 const bush=(x,y,w)=>{for(let j=0;j<7;j++)for(let i=-w;i<=w;i++)if(Math.hypot(i/w,(j-6)/7)<1-chance(i*5+j)*.12)dot(x+i,y-7+j,shade(x+i,y+j,.8-j/9-i/w*.25+(chance(i*9+j*4)-.5)*.5,near))}
 bush(25,192,9);bush(12,196,11);bush(100,196,7)
 rect(110,168,8,5,DARK);rect(111,166,6,6,'#7a5540');rect(110,165,8,3,'#c99a68');rect(112,166,4,1,'#8f6844')
 for(const [x,y] of [[20,171],[24,173],[104,172],[86,146]]){rect(x-1,y-2,4,2,'#d9534a');dot(x,y-2,'#fff5cf');rect(x,y,2,2,'#e9dcc0')}
 // Camp: two tents, logs to sit on, firewood and a ring of stones.
 const tent=(x,y,c)=>{for(let j=0;j<20;j++){const w=Math.floor(j*.72)+1;for(let i=-w;i<=w;i++)dot(x+i,y-20+j,Math.abs(i)===w?DARK:Math.abs(i)<(j-6)*.33?(i<0?'#241a2a':'#171526'):(i+w)%6===5?c[0]:shade(x+i,y-20+j,.7-i/w*.4,c))}rect(x,y-23,1,4,'#6b4630');rect(x-17,y-1,3,1,'#6b4630');rect(x+15,y-1,3,1,'#6b4630');rect(x+1,y-23,4,2,c[2])}
 tent(153,151,['#5b3a3c','#94614f','#cf9a70']);tent(207,151,['#34465b','#4f6d80','#86a9ac'])
 for(let i=0;i<6;i++){const x=187+(i%3)*4-(i>2?-2:0),y=164-(i>2?3:0);rect(x,y,4,4,DARK);rect(x,y,3,3,'#a97149');dot(x+1,y+1,'#e6c08a')}
 glow(ctx,180,184,74,'#ff7a2c',.38,.34);glow(ctx,180,184,40,'#ffb04a',.3,.34)
 for(const [x,w] of [[124,14],[222,14]]){rect(x,188,w,5,DARK);rect(x+1,188,w-2,1,'#b67f51');rect(x+1,189,w-2,2,'#8a5a3c');rect(x+1,191,w-2,1,'#5a3b2b');rect(x+w-3,188,3,4,'#c99a68');dot(x+w-2,190,'#7a5540')}
 for(let i=0;i<11;i++){const a=i/11*6.283,x=180+Math.cos(a)*15,y=187+Math.sin(a)*4;rect(x-2,y-1,4,3,'#3f3d4d');rect(x-2,y-1,3,1,'#9a8f94')}
 // Training ground: beaten earth, a fence, a target with arrows, a straw figure and a rack of swords.
 for(let y=146;y<194;y++)for(let x=250;x<360;x++){const d=Math.hypot((x-306)/54,(y-171)/22)+(noise(x/6,y/4)-.5)*.4;if(d<1&&threshold(x,y)<(1-d)*3)dot(x,y,shade(x,y,.25+noise(x/5,y/3)*.7,road))}
 for(const y of [134,140]){rect(258,y,102,3,DARK);rect(258,y,102,1,'#a97f5b');rect(258,y+1,102,1,'#7a5a42')}
 for(let x=261;x<360;x+=12){rect(x,130,4,16,DARK);rect(x+1,131,2,14,'#8a6a4e');rect(x+1,131,1,14,'#b08a66')}
 rect(261,160,2,9,'#6b4630');rect(274,160,2,9,'#6b4630')
 for(let j=-9;j<=9;j++)for(let i=-9;i<=9;i++){const d=Math.hypot(i,j);if(d<9.3)dot(268+i,154+j,d>8.2?DARK:d>6?'#f2e6c4':d>4?'#d9534a':d>2?'#f2e6c4':'#d9534a');if(d<8.2&&i+j>7)dot(268+i,154+j,'#a8893f')}
 for(const [x,y] of [[265,150],[271,157]]){rect(x,y,1,1,DARK);rect(x-5,y-2,5,1,'#c99a68');rect(x-6,y-3,2,2,'#fff5cf')}
 rect(341,170,4,12,DARK);rect(342,168,2,13,'#8a5a3c');rect(332,152,23,4,DARK);rect(333,153,21,2,'#a97149')
 for(let j=0;j<19;j++)for(let i=0;i<13;i++)if(j&&j<18||i>1&&i<11)dot(337+i,151+j,i===0||i===12?DARK:j===6||j===13?'#8a5a3c':shade(i,j,.8-i/16+(chance(i*7+j*3)-.5)*.6,['#9a7038','#d0a052','#f2d58c']))
 for(let j=0;j<9;j++)for(let i=0;i<9;i++)if(Math.hypot(i-4,j-4)<4.6)dot(339+i,142+j,Math.hypot(i-4,j-4)>3.7?DARK:shade(i,j,.9-i/12,['#b98d4e','#e6c98a','#fbe9b8']))
 rect(341,145,1,2,DARK);rect(345,145,1,2,DARK);rect(341,148,5,1,'#8a5a3c')
 for(let i=0;i<8;i++){dot(331+chance(i)*4,151+i,'#f2d58c');dot(353+chance(i+9)*4,151+i,'#d0a052')}
 if(weather){rect(0,0,360,200,weather==='storm'?'#0c142877':'#1c254044')}
 const canvas=document.createElement('canvas');canvas.width=1440;canvas.height=800
 const big=canvas.getContext('2d');big.imageSmoothingEnabled=false;big.scale(4,4);big.drawImage(small,0,0)
 big.font='bold 6px system-ui,sans-serif';big.textAlign='center'
 for(const [text,x,y] of [['Old mine',111,106],['Ruins',249,106],['Old road',284,125],['Library',56,106],['Town',180,106],['Inn',304,106],['Forest',56,197],['Camp',180,197],['Training ground',304,197]]){big.fillStyle='#10151ecc';const w=big.measureText(text).width+6;big.fillRect(x-w/2,y-6,w,8);big.fillStyle='#d5deee';big.fillText(text,x,y)}
 return canvas
}
