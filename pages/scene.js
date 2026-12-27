function paintCamp(ctx,tired=false,party=false){
 let seed=31
 const rand=n=>Math.floor((seed=seed*16807%2147483647)/2147483647*n)
 function rect(x,y,w,h,c){ctx.fillStyle=c;ctx.fillRect(Math.floor(x),Math.floor(y),w,h)}
 const sky=ctx.createLinearGradient(0,0,0,90)
 ;['#444784','#ab6995','#f8957d','#ffd284'].forEach((c,i)=>sky.addColorStop(i/3,c))
 rect(0,0,360,140,sky)
 for(let i=0;i<60;i++)rect(rand(360),rand(32),1,1,'#fff4d9')
 for(let y=-14;y<=14;y++){let w=Math.round(Math.sqrt(200-y*y));rect(180-w,42+y,2*w,1,'#ffe5a1')}
 for(let i=0;i<38;i++)rect(rand(360),23+rand(36),rand(40)+5,rand(2)+1,'#ffb89b77')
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
 for(let x of party?[45,135,225,315]:[116,242])rect(x-14,111,32,3,'#181725')
 function sprite(x,y,rows,palette,s=2){rows.forEach((row,j)=>[...row].forEach((n,i)=>{if(palette[n])rect(x+s*i,y+s*j,s,s,palette[n])}))}
 const base={k:'#19192e',f:'#f4b580',w:'#ffdda0',g:'#ffbe54',b:'#73414a',e:'#322033'}
 sprite(party?30:101,70,[
 '     kkkkk','   kklllllk','  klllaalllk','  kllaalllllk','  klallaawalk','wklallwffwwlk w',' fllawweffweff','  klawweffwek','  klaffwwwffk','  kalllggllak','  kkalwggwalk','  klkllwwllak','  kaklaaalaak','  klkgbbbbgak',' klaallwwllaak',' klalalwwlaaak','klaaaalwwlaaaak','kakkkkkkkkkkkak','    kbk  kbk','   kbbk  kbbk','   kkkk  kkkk'],{...base,a:'#2c8b82',l:'#82e7b2'})
 sprite(party?121:225,tired?74:72,[
 '    kkk  kk','  kkrookkork',' krrrooooorok',' krrroorooorrk','kkrrorrrrrorrk',' krrrfffffrrk',' krfwffffwfok',tired?' kfkeefffeekf':' kfwfefffefwk',tired?' kfffffffffk':' kfffefffefk','  kkffffffkk','  rrrrgggrrr',' kaaaarrraaak',' klllakgklllak',' kaaaalllaaaak',' kbfkalllakfbk',' kffkbbggbkffk','  kkkaaaaakkk','    kbk kbk','   kbbk kbbk','   kkkk kkkk'],{...base,r:'#9c3f3b',o:'#fa784e',a:'#637293',l:'#b7c7db'})
 if(party){
 sprite(211,70,[
 '     kkkkk','    kwwwwwk','   kwwgggwwk','  kwwrrgrrwwk','  kwrrrgrrrwk','  kwbfffffbwk','  kwfefwfefwk','  kwfffffffwk','  kwwffbffwwk','   kwwrrrwwk','  krwwrgrwwrk',' krrawrgwrarrk',' kwwawwrwwawwk',' kffkwgggwkffk','  kkawwrwwakk','  kawwwrwwwak',' kawwwwrwwwwak',' karrrrrrrrrak',' kkkkkkkkkkkkk','   kbbk kbbk','   kkkk kkkk'],{...base,w:'#fff2cd',a:'#cba398',r:'#e56846'})
 sprite(300,70,[
 '       kkkk','     kkllllkk','    kllaaalllk','   klaaaaaaalk','  klakkkkkkak','  kakbffffbkak','  kakfeffefkak','  kakffffffkak','  klaaffffaal k','   kllaggallk kb','  klaaallaaak kwb',' klakbbgbbkak kwb',' klakabbbakakkw b',' klfkaabbakffkw b',' kllkggbbgkk kw b',' klaaabbbaak kwb','klaakbbbbkalk kb','kakkkaakkkaak k','kk  kbk kbk kk','   kbbk kbbk','   kkkk kkkk'],{...base,l:'#90c960',a:'#39715a'})
 }
 sprite(168,86,['      y','     yy','     yo  y','  y yoo  y','  oyooy yo','  ooyyyyoor',' rooywwyoor',' royywwwyrr','  royyyyor','   rrrrrr',' bbkkkkkkbb','kkbbbbbbbbkk',' bbkkkkkkbb'],{y:'#ffb632',o:'#ff6e27',r:'#d9412e',w:'#fff2a2',b:'#ac6544',k:'#452538'})
 for(let i=0;i<13;i++)rect(170+rand(20),73+rand(23),1,2,'#ffd48a')
}
function paintIcon(ctx,kind,center){
 const rows={
  study:['kkkkk kkkkk','kwwwwkwwwwk','kwbbwkwbbwk','kwwwwkwwwwk','kwbbwkwbbwk','kwwwwkwwwwk','krrrrkrrrrk',' kkkkkkkkk '],
  train:['       kkk','      kssk','     kssk ','    kssk  ','kk kssk   ','kgkssk    ',' kggk     ','kbkgk     ','bk kk     '],
  rest:['       wwww','         w ','        w  ','wwwww  wwww','   w       ','  w        ',' w         ','wwwww      '],
 }[kind],colors={k:'#19192e',w:'#fff5cf',b:'#8a5a3c',r:'#9c3f3b',s:'#dce6f5',g:'#ffbe54'}
 rows.forEach((row,j)=>[...row].forEach((n,i)=>{
  if(colors[n]){ctx.fillStyle=colors[n];ctx.fillRect(center-Math.floor(rows[0].length/2)+i,56+j,1,1)}
 }))
}
