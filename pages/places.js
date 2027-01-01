// The places seen from close up, for stage.js. The pictures come from art/iso/bigcamp.py and art/iso/places.py.
// Optional view: [width,height] in picture dots. Omit to show the whole place.
// Places on the ground are [x,y] as in those files: x runs down to the right, y down to the left. A third number is the height, a fourth how far a lap reaches over a deep seat, so that the cushion does not cover it.
// top: dots above the back corner. look: what everyone faces. warm: lights at night as [x,y,reach in dots,height], as in art/iso. They throw the shadows of whoever stands there.
// stream: the middle of flowing water from start to end, how far it reaches to both sides, how high the water is, and how many glints take how long to run along it.
// fall: the sheet of a waterfall, from y to y at one x or from x to x at one y, where it ends, and how high it is.
// strings: where the lanterns of a festival hang, from one point to another, and how far they sag.
// spots: by activity, or else 'any', one for each of wizard, knight, cleric and ranger. Whoever sits on a log looks across it, not along it. They take one of 'rest' if there
// is none for what they do. logs: whoever turns their back sits further back on a log than on a stool. A third number is how many dots they sit above the ground.
// Without one there is no seat, and whoever would sit stands.
const upstairs=door=>({up:[[9.5,67,0],[9.5,18,26],[9.5,10,26],[door,10,26],[door,3,26]],gone:true})
// Where attackers stand. They come over the bridge.
const RAIDED=[[170,150],[183,136],[158,164],[178,166]],BRIDGE=[184,135]
const STAGES={
 // side: how far the ground reaches, where that is more than 160. Its depth picture also holds how high the ground is.
 camp:{label:'Camp',place:'camp',wide:1180,tall:820,top:180,side:280,view:[600,484],look:[126,126],warm:[[126,126,190,11],[179,99,80,19],[88,41,80,25],[196,146,80,26]],outside:true,logs:true,fireflies:true,rockets:true,entry:[[262,136]],
  strings:[[[196,146,25],[179,99,24],18],[[100,104.1,27.3],[152,62,21.8],62]],
  stream:{way:t=>[216+9*Math.sin(280*t/29)+4*Math.sin(280*t/13),280*t],wide:10,high:-5,glints:40,takes:30000},fall:{y:280,from:206,to:232,low:-22,high:17},
  spots:{any:[[105,144],[136,106],[143,166],[183,121]],rest:[[100.5,148,2],[132,100.5,2],[129,160.5,4],[159.5,130,4]],sleep:[[96,125],[144,108],[135,165],[148,144]],
   'make music':[[108,214],[150,208],[131,205.5,2],[142,218]]},looks:{'make music':[[131,205],[131,205],[131,240],[131,205]]},
  strolls:[[136,90,138,77],[149,100,149,94],[79,148,70,148],[134,172,124,177],[106,157,91,170],[170,120,179,109],[174,156,200,156],[148,144,126,126],[108,120,126,126],
   [75,48,75,30],[120,50,120,20],[190,185,215,189],[54,148,35,148],[212,135,212,170],[160,200,200,215]]},
 inn:{label:'Tavern',place:'inn',wide:536,tall:454,top:152,look:[74,84],warm:[[12,86,230,9],[66,84,170,29],[88,39.5,80,15]],entry:[[122,82]],guest:[31,40],board:[37,19,24],
  spots:{any:[[58,71],[70,105],[45,111],[36,73]],rest:[[24,82,5],[31,91,5],[25,102,5],[37,84,5]],dine:[[52.5,90.5,5],[80,72,5],[42.5,50.5,5],[88.5,103,5]],meet:[[42.5,50.5],[37,72.5],[58,71],[57,50]],work:[[76,31],[92,31],[108,31],[62,48]],sleep:[37,69,101,37].map(upstairs)},
  looks:{rest:[8,86],work:[90,60],meet:[31,40],dine:[[56,102],[92,74],[46,62],[100,108]]}},
 guestroom:{label:'Guest room',wide:372,tall:326,top:106,look:[50,50],warm:[[7,42,170,14]],entry:[[82,72]],bed:[5,23,9.5],bedside:[24,38]},
 market:{label:'Market',place:'town',wide:536,tall:450,top:148,look:[78,78],warm:[[58,60,140,24],[112,58,140,24]],outside:true,entry:[[122,92]],
  strings:[[[58,60,30],[112,58,30],52],[[58,60,30],[26,82,24],52],[[112,58,30],[78,88,23],52]],
  spots:{any:[[62,92],[92,96],[96,74],[76,96]],rest:[[87,110,5],[98,110,5],[92,96],[76,96]],food:[[97,34],[121,33],[80,40],[111,35]],cures:[[37,82],[48,84],[50,74],[45,92]]},
  looks:{food:[103,20],cures:[26,68]}},
 library:{label:'Library',place:'library',wide:486,tall:400,top:122,look:[65,62],warm:[[70,57,165,17],[27,100,125,27]],entry:[[110,78]],
  spots:{any:[[60,98],[84,98],[96,78],[44,102]],study:[[57,47,0],[73,47,0],[21,64,3,8],[38,92,5]],rest:[[57,47,0],[73,47,0],[21,64,3,8],[38,92,5]]}},
 training:{label:'Training ground',place:'training ground',wide:560,tall:445,top:130,look:[66,66],warm:[[112,84,170,24]],outside:true,logs:true,entry:[[128,72]],
  spots:{any:[[56,116],[68,116],[80,112],[92,104]],rest:[[56,110.5,4],[64,110.5,4],[72,110.5,4],[90,110]],train:[[82,40],[56,42],[84,74],[62,76]]},looks:{train:[[72,28],[48,32],[66,66],[24,74]]}},
 forest:{label:'Forest',place:'forest',wide:552,tall:483,top:172,look:[70,60],warm:[],outside:true,logs:true,fireflies:true,entry:[[126,61]],
  stream:{way:t=>[128*t,96+9*Math.sin(128*t/19)+3*Math.sin(128*t/7)],wide:5,glints:14,takes:19000},
  spots:{any:[[58,56],[84,60],[104,66],[38,56]],rest:[[48.5,78,4],[106,79.5,4],[61,82,4],[117,79.5,4]],gather:[[73,40],[117,42],[34,72],[80,80]]},looks:{rest:[[48.5,40],[106,40],[61,40],[117,40]],gather:[[64,34],[108,34],[26,66],[94,70]]}},
 // Only one person at a time is lost here, so everyone's shelter is the same bed of ferns by the hollow tree.
 deepforest:{label:'Deep forest',place:'deep forest',wide:518,tall:480,top:186,look:[60,60],warm:[],outside:true,logs:true,fireflies:true,entry:[[118,66]],
  spots:{any:[[60,64],[74,60],[72,72],[88,74]],rest:[[64,84.5,4],[76,84.5,4],[50,52,2],[88,74]],shelter:Array(4).fill([50,52,2]),gather:[[83,46],[84,66],[92,94],[42,84]]},looks:{gather:[[74,40],[92,60],[100,86],[32,88]]}},
 waterfall:{label:'Waterfall',place:'waterfall',wide:536,tall:486,top:184,look:[46,56],warm:[],outside:true,logs:true,fireflies:true,entry:[[120,66]],
  fall:{x:23.3,from:46,to:66,high:43},stream:{way:t=>[50+7*Math.sin((2+62*t)/15),62+62*t],wide:6,glints:12,takes:9000},
  spots:{any:[[86,56],[92,40],[80,96],[110,70]],rest:[[86,80.5,4],[94,80.5,4],[102,80.5,4],[110,70]],swim:[[72,62],[58,72],[66,52],[60,60]]},looks:{rest:[[86,40],[94,40],[102,40],[46,56]],swim:[100,70]}},
 river:{label:'River',place:'river',wide:552,tall:475,top:164,look:[70,58],warm:[],outside:true,logs:true,fireflies:true,entry:[[124,102]],
  stream:{way:t=>[128*t,58+9*Math.sin(128*t/23)+2*Math.sin(128*t/7)],wide:15,glints:34,takes:16000},
  spots:{any:[[80,86],[92,94],[60,90],[106,88]],rest:[[56,106.5,4],[64,106.5,4],[72,106.5,4],[92,94]],fish:[[72,81],[88,77],[58,86],[102,74]]},looks:{fish:[[72,58],[88,54],[58,62],[102,50]]}},
 quarry:{label:'Old quarry',place:'old quarry',wide:544,tall:510,top:204,look:[56,56],warm:[],outside:true,logs:true,fireflies:true,entry:[[120,72]],
  spots:{any:[[78,88],[95,92],[106,74],[66,84]],rest:[[60,104.5,4],[68,104.5,4],[97,118.5,4],[105,118.5,4]]},looks:{rest:[[60,40],[68,40],[97,40],[105,40]]}},
 mine:{label:'Old mine',place:'old mine',wide:544,tall:474,top:168,look:[56,56],warm:[],outside:true,logs:true,fireflies:true,entry:[[120,80]],
  spots:{any:[[78,88],[95,88],[110,65],[65,110]],rest:[[84,100.5,4],[92,100.5,4],[100,100.5,4],[110,88]]},looks:{rest:[[84,40],[92,40],[100,40],[56,56]]}},
 ruins:{label:'Ruins',place:'ruins',wide:544,tall:394,top:88,look:[60,56],warm:[],outside:true,logs:true,fireflies:true,entry:[[120,64]],
  spots:{any:[[78,88],[95,88],[110,65],[65,110]],rest:[[78,103.5,4],[86,103.5,4],[94,103.5,4],[110,88]]},looks:{rest:[[78,40],[86,40],[94,40],[60,56]]}},
 road:{label:'Old road',place:'old road',wide:544,tall:430,top:124,look:[66,60],warm:[],outside:true,logs:true,fireflies:true,entry:[[120,64]],
  spots:{any:[[78,88],[95,88],[110,65],[65,110]],rest:[[74,101.5,4],[82,101.5,4],[90,101.5,4],[110,88]]},looks:{rest:[[74,40],[82,40],[90,40],[66,60]]}},
}
// Activities that share a spot.
const SPOT_OF={forage:'gather','meet traveler':'meet','buy food':'food',buy:'food',feed:'food','buy medicine':'cures','buy bandages':'cures','buy potion':'cures','see healer':'cures',bring:'cures',brought:'cures',fetch:'cures'}
