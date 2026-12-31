// Characters are PNG files in art/characters, one image pixel per dot with a transparent background.
const art={}
const artReady=Promise.all(['wizard','knight','cleric','ranger'].flatMap(name=>[name,name+'-rest']).map(name=>{
 art[name]=new Image()
 art[name].src='/art/'+name+'.png'
 return art[name].decode().catch(()=>console.error('Missing art/characters/'+name+'.png'))
}))
// The canvas has four real pixels per scene unit. party lists [name, resting] from left to right.
function paintCamp(ctx,tired=false,party=null,night=false,weather=null){
 ctx.setTransform(4,0,0,4,0,0)
 let seed=31
 const rand=n=>Math.floor((seed=seed*16807%2147483647)/2147483647*n)
 function rect(x,y,w,h,c){ctx.fillStyle=c;ctx.fillRect(Math.floor(x),Math.floor(y),w,h)}
 const sky=ctx.createLinearGradient(0,0,0,90)
 const shades=night?['#101633','#202a53','#414574','#746596']:['#444784','#ab6995','#f8957d','#ffd284']
 shades.forEach((c,i)=>sky.addColorStop(i/3,c))
 rect(0,0,360,140,sky)
 for(let i=0;i<60;i++)rect(rand(360),rand(32),1,1,'#fff4d9')
 for(let y=-14;y<=14;y++){let w=Math.round(Math.sqrt(200-y*y));rect(180-w,42+y,2*w,1,night?'#e6efff':'#ffe5a1')}
 for(let i=0;i<38;i++)rect(rand(360),23+rand(36),rand(40)+5,rand(2)+1,night?'#94a6e533':'#ffb89b77')
 for(let j=0;j<3;j++)for(let x=0;x<360;x+=2){
 let y=57+j*13+Math.floor(11*Math.sin(x/24+j)+6*Math.sin(x/9+j)+rand(4))
 rect(x,y,2,110-y,['#995a78','#57496d','#303957'][j])}
 function pine(x,y,h,c){
 rect(x-1,y-h,3,h,c)
 for(let j=0;j<5;j++)for(let k=0;k<h*.26;k+=2){
 let w=Math.floor((k+1)*(.38+j*.1))+rand(2)
 rect(x-w,y-h+j*h*.14+k,2*w,2,c)}}
 for(let x=0;x<360;x+=6)pine(x,96,rand(34)+12,'#222d46')
 for(let x of [0,22,42,65,292,310,338,358])pine(x,108,140-Math.min(x,360-x)*1.3,'#141f33')
 rect(0,101,360,40,'#161e30')
 for(let i=0;i<450;i++)rect(rand(360),101+rand(40),rand(7)+1,1,['#303047','#483348','#243247'][rand(3)])
 for(let r=82;r>1;r-=3){ctx.fillStyle='#ff792307';ctx.beginPath();ctx.ellipse(180,108,r,r*.38,0,0,7);ctx.fill()}
 for(let x of party?[45,135,225,315]:[116,242])rect(x-17,111,34,3,'#181725')
 function sprite(x,y,rows,palette,s=2){rows.forEach((row,j)=>[...row].forEach((n,i)=>{if(palette[n])rect(x+s*i,y+s*j,s,s,palette[n])}))}
 const cast=party||[['wizard',false],['knight',tired]]
 const spots=party?[45,135,225,315]:[116,242]
 ctx.imageSmoothingEnabled=false
 cast.forEach(([name,resting],i)=>{
  const image=art[name+(resting?'-rest':'')]
  if(!image?.naturalWidth)return
  // Whole canvas pixels per dot keep the art sharp; every character ends up about 60 units tall.
  const dot=(Math.round(240/image.naturalHeight)||240/image.naturalHeight)/4
  const w=image.naturalWidth*dot,h=image.naturalHeight*dot
  ctx.drawImage(image,Math.round(spots[i]-w/2),113-h,w,h)
 })
 sprite(168,86,['      y','     yy','     yo  y','  y yoo  y','  oyooy yo','  ooyyyyoor',' rooywwyoor',' royywwwyrr','  royyyyor','   rrrrrr',' bbkkkkkkbb','kkbbbbbbbbkk',' bbkkkkkkbb'],{y:'#ffb632',o:'#ff6e27',r:'#d9412e',w:'#fff2a2',b:'#ac6544',k:'#452538'})
 for(let i=0;i<13;i++)rect(170+rand(20),73+rand(23),1,2,'#ffd48a')
 if(!weather)return
 // Weather lies over the finished picture, so the camp itself never changes.
 rect(0,0,360,140,weather==='storm'?'#0c142888':'#1c25404d')
 for(let i=0;i<(weather==='storm'?70:45);i++)rect(rand(400)-40,rand(16)-4,rand(50)+20,rand(6)+3,weather==='storm'?'#262f47cc':'#4a5270aa')
 if(weather!=='storm')return
 for(let i=0;i<420;i++){
  const x=rand(360),y=rand(140)
  for(let j=0;j<3;j++)rect(x-j,y+j*2,1,2,'#a9c3e688')
 }
}
function paintIcon(ctx,kind,center){
 const rows={
  eat:['   w   w   ','  w   w    ','   w   w   ',' kkkkkkkkk ','kgggrgggggk','kwwwwwwwwwk',' krrrrrrrk ','  krrrrrk  ','   kkkkk   '],
  gather:['   kkkkk   ','  kb   bk  ',' kb  l  bk ',' krrllrr k ','kgggggggggk',' kbgbgbgbk ',' kgbgbgbgk ','  kbgbgbk  ','   kkkkk   '],
  study:['kkkkk kkkkk','kwwwwkwwwwk','kwbbwkwbbwk','kwwwwkwwwwk','kwbbwkwbbwk','kwwwwkwwwwk','krrrrkrrrrk',' kkkkkkkkk '],
  train:['       kkk','      kssk','     kssk ','    kssk  ','kk kssk   ','kgkssk    ',' kggk     ','kbkgk     ','bk kk     '],
  rest:['    w w    ','   w w     ',' kkkkkkkk  ',' kwggggwkkk',' kwggggwk k',' kwggggwkkk','  kwwwwk   ',' kkkkkkkk  '],
  work:['    kkk    ','   kgggk   ','  kgwgggk  ',' kgwgkgggk ',' kgggkgggk ',' kgggkgggk ','  kgggggk  ','   kgggk   ','    kkk    '],
  dine:['           ','  w w w w  ','           ',' kkkkkkkkk ','kwwwwwwwwwk','kwrrgglrrwk',' kwwwwwwwk ','  kkkkkkk  ','           '],
  quest:['  kkkkk    ','  krrrkkkk ','  krrrrrrk ','  krrwrrrk ','  krrrrrrk ','  kkkkrrrk ','  kb  kkkk ','  kb       ','  kb       '],
  tend:['   kkkkk   ','   kwwwk   ','kkkkwrwkkkk','kwwwwrwwwwk','kwwrrrrrwwk','kwwwwrwwwwk','kkkkwrwkkkk','   kwwwk   ','   kkkkk   '],
  search:['   kkkk    ','  ksssskk  ',' kswsssk   ',' ksssssk   ',' ksssssk   ','  kssskbk  ','   kkk kbk ','        kbk','         kk'],
  'attend festival':['    kkkkkk ','    kggggk ','    kgkkgk ','    kgk kgk','    kgk kgk',' kkkkgkkkgk','kgggkkgggk ','kgggkkgggk ',' kkk  kkk  '],
  defend:[' kkkkkkkkk ',' ksssgsssk ',' ksssgsssk ',' kgggggggk ',' ksssgsssk ','  kssgssk  ','   ksgsk   ','    kgk    ','     k     '],
  sleep:['       wwww','         w ','        w  ','wwwww  wwww','   w       ','  w        ',' w         ','wwwww      '],
  'buy food':['   kkkkk   ','  kb   bk  ',' kb ggg bk ',' kbgwgwgbk ','kbbbbbbbbbk',' kblblblbk ',' klblblblk ','  kblblbk  ','   kkkkk   '],
  'buy medicine':['   kkkkk   ','   kbbbk   ','    kwk    ','   kwwwk   ','  kwwwwwk  ','  klllllk  ','  kllwllk  ','  klllllk  ','   kkkkk   '],
  'take medicine':['   kkkkk   ','   kbbbk   ','    kwk    ','   kwwwk   ','  kwwwwwk  ','  kwwwwwk  ','  kwwwwwk  ','  klllllk  ','   kkkkk   '],
  'drink potion':['    kkk    ','    kbk    ','    kwk    ','   kwwwk   ','  kwwwwwk  ','  krrwrrk  ','  krrrrrk  ','  krrrrrk  ','   kkkkk   '],
  'buy bandages':['  kkkkkkk  ',' kwwwwwwwk ','kwwwrrrwwwk','kwwwrrrwwwk','kwrrrrrrrwk','kwwwrrrwwwk','kwwwrrrwwwk',' kwwwwwwwk ','  kkkkkkk  '],
 }[{nurse:'tend',explore:'search','buy potion':'drink potion'}[kind]||kind]
 if(!rows)return
 const colors={k:'#19192e',w:'#fff5cf',b:'#8a5a3c',r:'#9c3f3b',s:'#dce6f5',g:'#ffbe54',l:'#94cf67'}
 rows.forEach((row,j)=>[...row].forEach((n,i)=>{
  if(colors[n]){ctx.fillStyle=colors[n];ctx.fillRect(center-Math.floor(rows[0].length/2)+i,42+j,1,1)}
 }))
}
