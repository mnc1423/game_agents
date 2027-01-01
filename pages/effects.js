// Lights and small signs around the characters, all drawn with code for stage.js.
const BAYER=[0,8,2,10,12,4,14,6,3,11,1,9,15,7,13,5]
const threshold=(x,y)=>(BAYER[(y&3)*4+(x&3)]+.5)/16
const chance=n=>{const s=Math.sin(n*127.1+31.7)*43758.5453;return s-Math.floor(s)}
// Soft light made of dots in four strengths. Kept, because the same lights are needed for every picture.
const lights={}
function glow(ctx,x,y,r,color,strength=1,flat=1){
 const key=[r,color,flat].join(),high=Math.ceil(r*flat)
 if(!inView(x-r,y-high,2*r,2*high))return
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
// Every spark is worked out from the time alone, so nothing has to be kept between two pictures.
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
 tended:(c,t,x,y,h)=>drift(c,t,'cross',x-1,y-h*.3,{n:5,life:1800,rise:28,wide:28}),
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
Object.assign(DOING,{'make music':DOING['attend festival'],fish:(c,t,x,y,h)=>{
  // The rod, the line and a float that dips now and then.
  const dip=t%5200<500?2:Math.round(Math.sin(t/700)),line=(ink,...at)=>{c.strokeStyle=ink;c.beginPath();c.moveTo(at[0]+.5,at[1]+.5);for(let i=2;i<at.length;i+=2)c.lineTo(at[i]+.5,at[i+1]+.5);c.stroke()}
  line('#8a5a3c',x+5,y-h*.4,x+22,y-h*.75);line('#fff5cf88',x+22,y-h*.75,x+28,y-15+dip)
  c.fillStyle='#fff5cf';c.fillRect(Math.round(x)+27,Math.round(y)-15+dip,3,1);c.fillStyle='#e8505b';c.fillRect(Math.round(x)+27,Math.round(y)-17+dip,3,2)
 },swim:(c,t,x,y,h)=>drift(c,t,'drop',x-1,y-6,{n:5,life:1100,rise:12,wide:30,inks:{r:'#bfe6ff'}}),forage:DOING.gather,dine:DOING.eat,fed:DOING.eat,bought:DOING.eat,nursed:DOING.tended,fetched:DOING.tended,'see healer':DOING.tended,brought:DOING.tended,'take medicine':DOING.tended,'drink potion':DOING.tended,nurse:DOING.tend,comfort:DOING.comforted,flee:DOING.walk,'hide behind':DOING.hide,
 'buy medicine':DOING['buy food'],'buy potion':DOING['buy food'],'buy bandages':DOING['buy food'],'buy trinket':DOING['buy food'],buy:DOING['buy food'],feed:DOING.eat,'prepare defenses':DOING.train,'repair bridge':DOING.train,attempt:DOING.train})
// An arrow on its way: gone is how much of it lies behind, from 0 to 1. After that it sticks where it hit, and stuck runs from 0 to 1.
function paintArrow(ctx,[x0,y0],[x1,y1],gone,stuck){
 const far=Math.hypot(x1-x0,y1-y0)||1,dx=(x1-x0)/far,dy=(y1-y0)/far,tip=Math.min(1,gone)*far,hit=gone>=1
 const dot=(ink,k,i=0,j=0)=>{if(k<0)return;ctx.fillStyle=ink;ctx.fillRect(Math.round(x0+dx*k)+i,Math.round(y0+dy*k)+j,1,1)}
 ctx.globalAlpha=hit?Math.min(1,2-2*stuck):1
 // Head, shaft and feathers over a dark edge. What has hit is in the target with its head.
 const from=hit?3:0
 for(let k=from-1;k<16;k++)for(const [i,j] of [[0,1],[0,-1],[1,0],[-1,0]])dot('#2a1a24',tip-k,i,j)
 for(let k=from;k<15;k++)dot(k<3?'#ffffff':k<11?'#f0c078':'#fff5cf',tip-k)
 if(!hit)for(let k=17;k<44;k++){ctx.globalAlpha=.75*(1-(k-16)/28);dot('#ffffff',tip-k)}
 ctx.globalAlpha=1
 if(hit&&stuck<.35)for(let i=0;i<5;i++){const a=i*1.3+.4,r=2+stuck*20;ctx.fillStyle=i%2?'#ffbe54':'#fff5cf';ctx.fillRect(Math.round(x1+Math.cos(a)*r),Math.round(y1+Math.sin(a)*r),1,1)}
}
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
  const [i,j]=person.bubble,bx=x+i,by=y-tall+j
  sign(ctx,'talk',bx,by)
  // One dot after the other lights up, as if they were speaking.
  ctx.fillStyle='#e8505b';ctx.fillRect(Math.round(bx)+1+3*(Math.floor(now/350)%3),Math.round(by)+2,1,1)
 }
}
