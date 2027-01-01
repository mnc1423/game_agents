// Characters are PNG files in art/characters, one image pixel per dot with a transparent background.
const art={}
const artReady=Promise.all(['wizard','knight','cleric','ranger'].flatMap(name=>[name,name+'-rest']).map(name=>{
 art[name]=new Image()
 art[name].src='/art/'+name+'.png'
 return art[name].decode().catch(()=>console.error('Missing art/characters/'+name+'.png'))
}))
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
  fish:['           ','   kkkkk  k','  kssssskkk','ksswssssssk','kskwssssssk',' kssssskksk','  kkkkk  k ','           ','           '],
  swim:['           ','  ww   ww  ',' wsswkwssw ','ws  sws  sw','           ','  ww   ww  ',' wsswkwssw ','ws  sws  sw','           '],
  'play dice':['  kkkkkkk  ',' kwwwwwwwk ',' kwkwwwkwk ',' kwwwwwwwk ',' kwwwkwwwk ',' kwwwwwwwk ',' kwkwwwkwk ',' kwwwwwwwk ','  kkkkkkk  '],
 }[{nurse:'tend',bring:'tend',fetch:'tend','see healer':'tend','make music':'attend festival',explore:'search','buy potion':'drink potion'}[kind]||kind]
 if(!rows)return
 const colors={k:'#19192e',w:'#fff5cf',b:'#8a5a3c',r:'#9c3f3b',s:'#dce6f5',g:'#ffbe54',l:'#94cf67'}
 rows.forEach((row,j)=>[...row].forEach((n,i)=>{
  if(colors[n]){ctx.fillStyle=colors[n];ctx.fillRect(center-Math.floor(rows[0].length/2)+i,42+j,1,1)}
 }))
}
