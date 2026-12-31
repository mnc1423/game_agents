// Healing, sword cuts and spells for stage.js, played by pixelfx (https://github.com/patch-gg/pixelfx, MIT, see pages/pixelfx).
// Its files are modules, so they arrive a moment after the page. Until then, and if they are missing, nothing is drawn.
const SPELLS={},spellsReady=Promise.all([['core','core/index'],['heal','fx/holy/heal'],['slash','fx/melee/sword-slash'],['burst','fx/arcane/mana-burst']]
 .map(([name,file])=>import('/pixelfx/'+file+'.js').then(module=>SPELLS[name]=module))).catch(error=>console.error('No pixelfx: '+error))
const TEAL=['#0b2f3a','#0f5560','#148a8c','#2fc0b4','#6fe6d2','#b5f7e8','#e6fffa','#ffffff']
// Which effect goes with what they do: from which moment of a round (in seconds) it starts, and how long a round is.
const CASTS={heal:{round:4,at:.4},slash:{round:1.4,at:.8},burst:{round:2.8,at:.78}}
// The figure as pixelfx wants it: its dots, with the feet at 0,0.
function actorOf(image,lift){
 const {width:w,height:h,data}=readDots(image),pixels=new Uint32Array(data.buffer),mask=Uint8Array.from(pixels,c=>c>>>24?1:0),x=-Math.floor(w/2),y=1-h-lift
 return {mask:{w,h,data:mask},pixels,x,y,w,h,k:2,head:[0,y],chest:[0,y+20]}
}
// Move the effect of one character on to now. time runs in milliseconds, in the same rounds as the drawings.
function playSpell(one,name,time,{flip=false,image,lift=0}={}){
 if(!name||!SPELLS.core||!SPELLS[name]){one.spell=null;return}
 // The drawing already looks the way they face, so light on their body is never turned again.
 const actor=name==='heal'?actorOf(image,lift):null;if(actor)flip=false
 const {round,at}=CASTS[name],turn=Math.floor((time/1000-at)/round),t=(time/1000-at)-turn*round,module=SPELLS[name],meta=module.meta
 if(one.spell?.name!==name||one.spell.turn!==turn||one.spell.flip!==flip){
  // An effect that would start in the middle waits for the next round.
  if(t>.3){if(one.spell?.name!==name||one.spell.flip!==flip)one.spell=null;return}
  const half=Math.max(meta.origin[0],meta.size[0]-meta.origin[0]),wide=half*2,tall=meta.size[1]
  const fx=SPELLS.core.createFx(module,{x:half,y:meta.origin[1],flip,seed:turn%97+1,...name==='burst'?{palette:TEAL,light:.6}:{},...actor?{actor,light:.6}:{}})
  one.spell={name,turn,flip,fx,actor,half,foot:meta.origin[1],frame:SPELLS.core.createFrame(wide,tall),page:Object.assign(document.createElement('canvas'),{width:wide,height:tall}),t:0}
 }
 // Their pose changes while the light rises, and the light goes with it.
 const spell=one.spell;if(actor)Object.assign(spell.actor,actor)
 spell.fx.update(Math.min(.2,Math.max(0,t-spell.t)));spell.t=t
}
// Paint the part behind the character or the part in front: first the dots, then the light on top.
function paintSpell(ctx,one,layer,x,y){
 const spell=one.spell;if(!spell||spell.fx.done())return
 if(!inView(x-spell.half,y-spell.foot,spell.page.width,spell.page.height))return
 const {frame,page}=spell,own=page.getContext('2d'),{clearFrame,composite}=SPELLS.core
 clearFrame(frame);spell.fx.draw(frame,layer)
 const dots=own.createImageData(frame.w,frame.h);composite(frame,dots.data,null,0);own.putImageData(dots,0,0);ctx.drawImage(page,x-spell.half,y-spell.foot)
 frame.color.fill(0xff000000);composite(frame,dots.data);own.putImageData(dots,0,0)
 ctx.globalCompositeOperation='lighter';ctx.drawImage(page,x-spell.half,y-spell.foot);ctx.globalCompositeOperation='source-over'
}
