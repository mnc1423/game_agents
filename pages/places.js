// The places seen from close up, for stage.js. The pictures come from art/iso/camp.py and art/iso/places.py.
// Places on the ground are [x,y] as in those files: x runs down to the right, y down to the left. A third number is the height.
// top: dots above the back corner. look: what everyone faces. warm: lights at night, with their reach.
// strings: where the lanterns of a festival hang, from one point to another, and how far they sag.
// spots: by activity, or else 'any', one for each of wizard, knight, cleric and ranger.
const upstairs=door=>({up:[[9.5,67,0],[9.5,18,26],[9.5,10,26],[door,10,26],[door,3,26]],gone:true})
const RAIDED=[[119,102],[128,93],[108,114],[132,107]]
const STAGES={
 // The camp has ways of its own, from the path at the lower right around the logs and the fire.
 camp:{label:'Camp',place:'camp',wide:600,tall:462,top:134,look:[74,74],warm:[[74,74,190]],outside:true,fireflies:true,rockets:true,entry:[[136,82],[114,91],[93,93]],
  strings:[[[22,58,32.3],[13.5,96.5,31.4],52],[[48,52.1,27.3],[100,10,21.8],62]],
  ways:[[[74,94],[50,92]],[[94,56],[87,51]],[[94,56],[62,51]],[[94,60],[109,60],[110,76]]]},
 inn:{label:'Tavern',place:'inn',wide:536,tall:454,top:152,look:[74,84],warm:[[8,86,190],[66,84,130],[90,40,120]],entry:[[122,82]],guest:[31,40],board:[37,19,24],
  spots:{any:[[58,71],[70,105],[45,111],[36,73]],rest:[[24,82],[31,91],[25,102],[37,84]],work:[[76,31],[92,31],[108,31],[62,48]],sleep:[37,69,101,37].map(upstairs)},
  looks:{rest:[8,86],work:[90,60]}},
 guestroom:{label:'Guest room',wide:372,tall:326,top:106,look:[50,50],warm:[[7,42,150]],entry:[[82,72]],bed:[8,23,9.5],bedside:[24,38]},
 market:{label:'Market',place:'town',wide:536,tall:450,top:148,look:[78,78],warm:[[58,60,130],[112,58,130]],outside:true,entry:[[122,92]],
  strings:[[[58,60,30],[112,58,30],52],[[58,60,30],[26,82,24],52],[[112,58,30],[78,88,23],52]],
  spots:{any:[[62,92],[92,96],[96,74],[76,96]],food:[[90,34],[118,34],[80,40],[104,34]],cures:[[37,82],[48,84],[50,74],[45,92]]},
  looks:{food:[103,20],cures:[26,68]}},
 library:{label:'Library',place:'library',wide:486,tall:400,top:122,look:[65,62],warm:[[64,60,170],[27,100,130]],entry:[[110,78]],
  spots:{any:[[60,98],[84,98],[96,78],[44,102]],study:[[57,49],[73,49],[26,65],[38,92]]}},
 training:{label:'Training ground',place:'training ground',wide:560,tall:445,top:130,look:[66,66],warm:[[112,84,150]],outside:true,entry:[[128,72]],
  spots:{any:[[56,116],[68,116],[80,112],[92,104]],train:[[82,40],[56,42],[84,74],[62,76]]},looks:{train:[[72,28],[48,32],[66,66],[24,74]]}},
 forest:{label:'Forest',place:'forest',wide:552,tall:483,top:172,look:[70,60],warm:[],outside:true,fireflies:true,entry:[[126,61]],
  spots:{any:[[58,56],[84,60],[104,66],[38,56]],gather:[[73,40],[117,42],[34,72],[80,80]]},looks:{gather:[[64,34],[108,34],[26,66],[94,70]]}},
}
// Activities that share a spot.
const SPOT_OF={'buy food':'food',buy:'food',feed:'food','buy medicine':'cures','buy bandages':'cures','buy potion':'cures'}
