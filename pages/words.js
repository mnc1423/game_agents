// What characters can do, in words.
const kinds = {sleep:'Sleeping', rest:'Resting', study:'Studying', train:'Training', eat:'Eating', gather:'Gathering', work:'Working', dine:'Eating a bought meal', 'buy food':'Buying food', 'buy bandages':'Buying bandages', 'buy medicine':'Buying medicine', 'take medicine':'Taking medicine', 'buy potion':'Buying a healing potion', 'drink potion':'Drinking a healing potion', 'see healer':'Seeing the healer', fish:'Fishing', swim:'Swimming', 'play dice':'Playing dice', 'make music':'Making music'}
const doingWords = {...kinds, mine:'Working in the old mine', quest:'Out on a quest', tend:'Treating wounds', tended:'Having wounds treated', nurse:'Looking after someone sick', nursed:'Being looked after', bring:'Taking someone to the healer', brought:'Being taken to the healer', fetch:'Fetching the healer', fetched:'Waiting for the healer', feed:'Cooking for someone', search:'Searching for someone', 'keep watch':'Keeping watch', 'prepare defenses':'Preparing defenses', defend:'Defending', hide:'Hiding', 'hide behind':'Hiding behind someone', flee:'Fleeing', 'meet traveler':'Listening to the traveler', 'buy trinket':'Buying a trinket', 'repair bridge':'Repairing the bridge', 'attend festival':'Celebrating', explore:'Exploring the forest', attempt:'Taking the last step of a goal', comfort:'Keeping someone company', comforted:'Being kept company', shelter:'Sheltering', 'call out':'Calling for help', 'try to get home':'Looking for the way home', forage:'Looking for berries and roots', fed:'Eating a shared meal', buy:'Buying someone a meal', bought:'Eating a gifted meal'}
// What a model is told, in three groups. Each has one color on every page.
const GROUPS = {'State':['state','how they are'], 'Situation':['situation','what is going on around them'], 'Memory and people':['memory','what they remember and think of others']}
// The facts of one topic as text to read: sentences follow each other, single words get commas.
function factText(facts) {
  const text = facts.reduce((all,fact) => all+(/[.!?"]$/.test(all) ? ' ' : /^[A-Z]/.test(fact) ? '. ' : ', ')+fact)
  return text[0].toUpperCase()+text.slice(1)
}
// Facts without a topic of their own are only sentences, so repeating them as a title says nothing.
const factLabel = part => part.key.includes(':') ? 'Also' : part.label
