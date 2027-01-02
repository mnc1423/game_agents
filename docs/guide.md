# Guide to the pages and rules

[Back to the README](../README.md)

[Simulation](#simulation) · [The save](#the-save) · [Live tree](#live-tree) · [Knowledge](#knowledge) · [Why this choice?](#why-this-choice) · [Scenario Lab](#scenario-lab)

## Simulation

Open [Simulation](http://127.0.0.1:8765/), the first page, to assign activities such as Sleep, Study or Gather. The picture is on the left. The sidebar has the clock and the controls, and below them a tab for each character, **World** with the events you can start, and **Journal**. On a narrow screen the sidebar moves below the picture. The buttons above the picture choose what you see, and each shows how many are there. **Camp**, **Tavern**, **Market**, **Library**, **Training ground**, **Forest**, **Deep forest**, **Waterfall**, **River**, **Old quarry**, **Old mine**, **Ruins** and **Old road** show one place from close up, seen at an angle: whoever is there sits, eats, trains or shops where that is done, and others walk in and out around the furniture. Guests who sleep at the inn go upstairs, and **Guest room** shows them in bed, one room at a time. The place under a character’s name below the picture takes you there. Whoever is somewhere without a picture of its own is named in a line above. Whoever has nothing to do strolls around, unless they are sick or badly hurt. When two of them talk, or one treats, nurses, feeds or comforts another, one walks over and they face each other. This is only the picture: who talks to whom is decided in the simulation. After a chat they stay together for about eight seconds, so you also see chats that a long time step passed by. They sit down to rest, eat or read. For the night they yawn, roll out a bed and lie down step by step, and in the morning they get up again. Whoever drinks a potion opens the bottle, drinks and wipes their mouth. A bad wound makes them stagger, and with very little health left they fall and lie there for a few seconds before they get up. After an attack that was driven off they cheer, and at a festival they jump for joy now and then. This too only shows what the simulation has already decided. Small signs show what they are doing. Wolves or bandits run over the bridge into the camp during an attack, spread out and turn on whoever is nearest, and a visiting traveler waits in the tavern. A notice on the board at the inn means a quest is open. Small effects show the rest: green bubbles for sickness, falling red drops for poor health, a rain cloud for grief, crosses for care, hearts for comfort and a speech bubble during a chat. Storms bring rain and lightning, and festivals bring lanterns to the camp and the market. At night their fireworks show behind the trees at the upper end of the camp. Each character’s latest line is below the picture. If your system asks for less motion, nothing moves. Select a name to focus their card. The effects are drawn with code in `pages/effects.js`. Healing, the Knight’s sword cuts and the Mage’s spell in an attack come from [pixelfx](https://github.com/patch-gg/pixelfx) (MIT). Its core and these three effects are in `pages/pixelfx`, unchanged, and `pages/spells.js` plays them. Ranger’s arrows are drawn with code, because the one from pixelfx only flies sideways. They hit the target in training and an attacker in a raid. In a raid everyone at camp runs instead of walking, and between two strokes the fighters dash or roll to one side of their post and back. Whoever is badly hurt does not roll. The camp is a small 3D model that `art/iso/bigcamp.py` turns into dots (needs Pillow and NumPy), and `pages/stage.js` puts everyone into it. `art/iso/places.py` draws the inn, a guest room, the market, the library, the training ground, the forest, the deep forest, the waterfall, the river, the old quarry, the old mine, the ruins and the old road in the same way. `pages/places.js` says where people sit, stand, stroll and come in, and the `-depth` pictures also hold the floor plan they walk by. The camp is larger than the view and has a hill with a lookout, a brook and a bridge. The picture follows whoever is there, or the one you select. Drag it or use the arrow keys to look around, and double-click it or press **Follow** to go back. Its `-depth` picture also holds how high the ground is. They walk around each other too: when two meet, one waits and the other goes around, and if there is no way past for a few seconds they squeeze by. `art/iso/paint.py` writes these pictures out for painting over with an image model and lays the result back on the model, dot by dot. Finished paintings are in `art/painted`. Every place is painted: the camp, the library, the training ground, both forests, the waterfall, the river, the old quarry, the old mine, the ruins and the old road by Nano Banana, the tavern, the guest room and the market by GPT. Their furniture is painted piece by piece, in `art/painted/things`, and `THINGS` in `places.py` says where each piece stands, so a table can be moved without painting anything again. The light is not in the paintings. `art/iso/light.py` calculates it from the model: the sun, the moon, daylight and moonlight through the windows, and every fire, lamp and candle with the shadows it throws. The `-dim` pictures show the night with low flames, and the page mixes them in to let the light flicker. On the page everyone is as bright as the floor where they stand, and their own shadow turns away from the nearest flame, or by day from the sun. After adding a lamp to a place, also list it under `warm` in `pages/places.js`. All four turn to face where they walk there. Their `-turns.png` pictures have a row for each of eight directions, with eight steps, closed eyes and, for two directions, sitting. `art/knight.py` makes the Knight’s and `art/turns.py` the others’, each from five pictures by Nano Banana or GPT (needs Pillow and NumPy). The `-poses.png` pictures show each of them asleep on a bedroll, sitting, eating, reading, bandaging, gathering and serving. The page lets them breathe. The `-bed.png` pictures have twelve steps of going to sleep, made by `art/turns.py bed`. The `-moves.png` pictures, made by `art/turns.py moves`, have drinking, cheering, falling and a second step for eating, gathering and bandaging. `ACTS` in `pages/stage.js` says how long each drawing shows, and `actFor` when they stagger, fall or cheer. The `-fight.png` pictures have eight steps of a fight, from the front and from behind. Wolves and bandits have `-turns.png` and `-fight.png` pictures too, drawn by GPT. GPT drew the poses and fights as well, `art/turns.py poses` and `art/turns.py fight` put them on the dot grid, and `poseFor` in `pages/stage.js` picks one. Characters are PNG files in `art/characters` (one image pixel per dot, transparent background, about 45 pixels tall), so you can replace any of them. `-rest` files are the closed-eye versions used for sleep and blinking. The `-walk-1` to `-walk-4` and `-sit` files are made from the standing drawings by `art/animate.py` (needs Pillow), so run it again after replacing a drawing and adjust the leg positions at its top. Without them a character hops instead of walking. The standing drawings come from the pictures in `art/reference`, brought down to one pixel per dot by `art/from_reference.py` (needs Pillow and NumPy). The bandit, traveler and wolf are based on free (CC0) starter art from [nb3-pixel-craft](https://github.com/cayden970207/nb3-pixel-craft). Earlier full-size drawings are in `art/original-size`. Press **Play** to let time run at 5, 15 or 60 game minutes per second, and **Pause** to stop. It waits while the page is hidden, and stops if something goes wrong. With a local model, time slows down to wait for each decision. You can also advance game time in steps or use **Next finish** to reach the first activity finish. Finished activities update your saved characters and journal.

Big events appear briefly above the picture. **Go there** shows the place when it has a picture. **Journal** shows up to six highlights per day in time order, with earlier days folded up. The recap covers today and yesterday, and keeps earlier days while the page is open. **Sound** starts off and remembers its setting. Sounds play only while time runs and the page is visible.

Each character’s tab shows what a model would be told about them at this moment, in three groups that have the same colors on every page:

- **State** (green): how they are, such as body, feelings, goal and coins. The bars show the exact numbers. The model only reads the words.
- **Situation** (blue): what is going on around them, such as time, place, company, food and danger, as far as they know.
- **Memory and people** (violet): what they remember, promised and think of others.

A pressing fact has a red title. “In their reason” marks what the reason for their current choice mentions. **See what led to it** opens [Why this choice?](#why-this-choice). Below the notes you can **choose an activity** yourself, or **ask** the character a question. They answer from the same notes. Asking changes nothing, and someone asleep cannot answer. **Unload model** frees the GPU until a model is needed again.

Turn on **NPCs choose** to let each character score available activities by needs, interests, personality, effort and recent repetition. A saved-seed impulse can break close calls. How far it reaches depends on personality, from 3 to 12 points: Ranger starts at 7 and Wizard at 4. Resting happens at camp or the inn, studying at the library and training at the training ground. Characters know only what they did, saw or were told, and prefer places without people they distrust. Busy NPCs may change their minds ten minutes after something important:

- someone they resent or a friend arrives
- someone beside them looks hurt, sick, hungry or tired
- they become very hungry, very sleepy or exhausted
- they are told about a rescue or betrayal involving someone they care about or resent
- they notice or hear about gathering clouds, or a storm breaks or passes

They can stay, talk, offer or ask for help, or leave. Without a model, only a resented person or their own body makes them leave to do something alone. The further along an activity is, the harder it is to abandon. Reviews are at least an hour apart unless a storm breaks or someone resented or badly hurt appears.
 Idle NPCs reconsider every 10 minutes.

Each waking hour adds 4 sleepiness. From 85, sleepiness drains energy and mood. At camp or the inn, a one-hour rest is an awake break that restores a little energy. People can take breaks together. Eight hours of sleep restores energy and health and relieves sleepiness, fatigue, stress and pain. Sleep is available from 30 sleepiness between 22:00 and 06:00, from 75 otherwise, or whenever fatigue reaches 80 or energy falls to 20. Night favors sleep, but hunger, injuries and personal priorities still matter. Sleepers miss events around them and cannot be interrupted by others.

Hunger rises by 5 each waking hour and half as fast during sleep. From 70 it drains energy and mood, and practice for a personal goal counts half. At 25 hunger an NPC can eat at camp for half an hour, using one portion and reducing hunger by 50. Two hours gathering in the forest brings back three portions. Camp starts with six and holds twenty. Away from camp, characters rely on the count they last saw.

**Looking ahead.** Characters who are awake know up to two things that are coming, the most urgent first: hunger or sleepiness that will start to wear them down within six hours, too few meals at camp for everyone, and the market opening or closing within three hours if they could go there. The notes only state these facts. What to do about them is up to the character.

After six straight hours at 70 hunger or more, even asleep, a person remembers going very hungry. For three days they feel uneasy about running out of food and can eat at camp even when full. Only they know the feeling. Another spell counts after they eat.

Each NPC has their own coins and starts with 10. A two-hour shift at the inn pays 8 and is tiring. Leaving early pays for the time worked. A meal at the inn costs 4 coins, reduces hunger by 50 and uses no camp food. An NPC at the inn can pay for someone there who looks hungry, or ask someone to pay when they cannot afford a meal. The other may refuse, and both remember it. Nobody can see how many coins another NPC has. Without a model, characters work more when they have few coins and prefer camp food while it is in front of them.

The **town** is a 90-minute round trip. Its market opens from 06:00 to 18:00 and refills every morning with 8 portions of food, 2 rolls of bandages, 2 doses of medicine and 2 healing potions.

- **Food** costs 2 coins a portion. One trip brings back up to 5 portions for the camp stores, as many as the NPC can pay for.
- **Bandages** cost 5 coins a roll. An NPC can keep up to 3, and nobody else can see them. Treating someone’s wounds uses one roll and adds 15 health and 15 less pain.

- **Medicine** costs 6 coins a dose, up to 3 each. It removes 25 illness, taken alone or given while looking after someone sick.

They pay at the market, so leaving early buys nothing. NPCs only know that something has sold out if they were there or someone told them. Without a model, they shop when camp food is short and they have coins to spare, and buy bandages when they know someone is hurt.

**Bring a storm** starts an event that affects everyone. Dark clouds gather first, and the storm breaks two hours later. It lasts 12 to 24 hours.

- **Clouds** can be seen at camp, in town, in the forest and at the training ground. Someone in the library or at the inn only knows if they go outside or are told.
- **The storm** closes the forest, the training ground and the road to town. Anyone there stops early and returns to camp soaked. Walking anywhere during it costs 5 fatigue and 5 mood. Everyone awake knows about it, but nobody knows how long it will last.

Without a model, NPCs who know about the clouds are keener to gather food, and prefer to stay where they are during the storm. **Make someone ill** picks one character. The illness starts at 60 out of 100 and usually lasts one or two days.

- **While ill**, they lose energy and mood each hour. From 50 they are too weak to train, gather, work or walk to town.
- **Recovery** is fastest asleep, then resting. Others can look after them for half an hour, which removes 10 illness, and medicine removes more. Without sleep, rest or help it does not improve.
- **Others** see it from 25, if they are in the same place. Each hour together carries a 1 in 12 chance of catching it. Those who recover cannot catch it again for a week.

**Someone goes missing** sends one character for a walk that ends badly. They fall and lose their way deep in the forest.

- **The lost character** can shelter, call out, look for berries and roots (an hour, 25 less hunger) or try to find the way home, which works one time in four. They get weaker each hour, but nobody dies. After two days they struggle home alone.
- **The others** only saw them leave. After 8 waking hours without a sighting they count someone as missing. They can ask each other when they last saw that person.
- **A search** takes 90 minutes and covers one of three parts of the forest. It succeeds in the right part, or anywhere if the lost character is calling out. Searchers bring them back, and the rescue is remembered. An empty search is remembered too, and can be told.
- **In a storm** nobody can search.

Without a model, compassion, friendship and the hours apart decide whether someone searches.

**Report them back** sends a passer-by to one searcher while someone is missing. This can also happen by chance. Friends and passers-by say whether they saw the friend at camp or heard the news from someone else. The listener can stop, keep searching or go to camp to check. If the friend is absent, the listener remembers who gave them the wrong news. Anyone who stops can notice the absence again after eight waking hours. When the two meet again, the lost friend can learn who stopped looking.

**Start a food shortage** spoils half of the camp stores. For three days, gathering brings back 1 portion instead of 3, and the market has half its usual food at 4 coins a portion.

- **Finding out:** NPCs learn of the poor harvest by gathering, and of the prices by visiting town. They can tell each other. They go on believing it until they see or hear that it is over.
- **Agreements:** two characters can agree to eat camp food only from 60 hunger. Eating earlier in front of the other breaks it.
- **What others remember:** who brought food when camp was short, who broke an agreement, and who ate one of the last portions while they were hungry.

Without a model, compassion and duty make characters leave food for others, less so the hungrier they are.

**Send a thief** brings an outsider who waits until nobody awake is at camp. They take half the food stores or up to 10 coins from someone asleep.

- **Finding out:** anyone awake at camp notices missing food. Only the owner notices missing coins. Now and then someone outdoors sees a stranger hurrying away, which settles the question for them and for anyone they tell.
- **Asking around:** characters can ask someone what they know about the theft, once per person. The other can answer, name someone they suspect, or decline to answer. The answer comes from what they know, so a witness settles it. A thief in the party can lie. Whoever asked remembers the answer.
- **Suspicion:** characters can tell someone whom they suspect, or accuse a person to their face. A suspicion always stays marked as unproven, also when it is passed on. Someone wrongly accused trusts the accuser less and resents it.
- **Keeping watch:** the thief tries again exactly one day later. Anyone keeping watch at camp catches them and gets everything back. Someone merely awake scares them off.
- **Party thieves:** with **NPCs may steal** on, a character with fewer than 4 coins can take up to 10 from a sleeping companion when nobody else is awake there. This is rare. They can confess and give back what they still have, or deny it when accused. It is off by default.

After three days they stop asking around about the theft.

**Attack the camp** sends wolves or bandits. Their tracks show in the forest at once, and they reach camp six hours later.

- **Warning:** only someone in the forest sees the tracks, and can tell the others. Anyone who knows can spend 90 minutes preparing defenses, up to twice. That only helps if someone then fights.
- **The attack** lasts half an hour. Everyone at camp drops what they are doing, wakes up and chooses to defend, protect one companion, hide, or flee to the inn. Each can see what the others are doing.
- **The result** depends on how many fight, how fit and skilled they are, and the defenses. Two or three healthy defenders usually win. If they lose, half the food goes. Defenders get hurt, more so when they lose or protect someone, but nobody dies.
- **Afterwards** they remember who fought beside them, who protected them and who ran.

Without a model, courage and duty favor fighting, while caution, fear and wounds favor hiding or running.

### A reference for the inn

The innkeeper sometimes asks for a reference when random events are on. **Ask for a reference** in World starts the same conversation. The innkeeper asks the person who likes the candidate most among those who know of a broken commitment in the past two weeks.

The post lasts five days. The first full shift each day pays 12 coins instead of 8. A full trial shift secures the rest of the post, and leaving it early ends the post. If someone leaves early after getting the post on a reference that left out the incident, the innkeeper tells the person who gave it and stops asking them for two weeks.

### The healer

A healer in town treats wounds, pain and illness at once, between 06:00 and 18:00 and not in a storm. It takes two and a half hours, costs 12 coins and works once a day for each person.

- **Alone:** whoever is hurt (health under 70) or visibly sick and can still walk to town.
- **Taken there, or fetched to camp:** with health under 50, or too sick to walk, they can ask someone to take them to the healer or to fetch the healer. Others can offer it too. Both are busy until it is over. Whoever is treated pays. If they cannot, the other one pays and is owed the coins.
- **It does not always work:** of 20 visits 12 go well (health +40, pain −40, illness −50), 3 go well but cost 4 coins more than agreed, 3 hardly help and 2 make it worse.
- **What is remembered:** how the visit went, and who took them or fetched the healer. They can tell others how it went, and whoever went along saw it.

`actions/healer.py` holds the numbers and `simulation/healing.py` what happens.

### Fear and healing potions

Being wounded in an attack, on a quest or lost in the forest frightens people. The deeper the wound and the closer to death, the greater the fear. Caution makes it stronger and courage weaker. Fear fades by 4% an hour, much slower than other feelings, so someone can be healed and still afraid a day later. They remember being badly hurt, and their notes name it as the reason for their fear.

Everyone starts a new game with 2 healing potions, and the market sells more for 8 coins. A potion takes 10 minutes and heals up to 30 health, also in the middle of an attack or lost in the forest. It can also be drunk by someone who is not hurt. The model is told that it would heal nothing, and still decides for itself. Someone very afraid (60 or more) within a day of being badly hurt is not so sure: their notes say that their heart is racing, that they can still feel the wound and that they cannot tell if it has really closed. In tests with Qwen3.5 9B, a terrified but healed Wizard drank a pointless potion within an hour in 7 of 16 tries, a calm one never, and a frightened Knight went training every time. Others who are there see it and may talk about it. Saves from before this start without potions.

**Overdoing it.** Below 50 health, two hours of training or a quest also cost 10 health and add 15 pain and 10 more fatigue. Gathering, working, exploring, searching for someone, lifting the great stone, running the course, repairing the bridge and preparing defenses cost 4 health and add 6 pain and 5 more fatigue. It never brings anyone below 15 health. Stopping early costs less. A model reads this beside the choice as a fact, and may still choose it. Without a model, it lowers the score.

**Fear of a place.** Whoever got lost in the forest or was badly hurt somewhere other than camp stays afraid of that place for four days: the cautious more, the brave less. The whole forest counts as one place. It fades with time, and halves every time they go back and nothing happens. Nobody is kept away. A model reads when and how it happened, whether they have been back, and beside each choice that leads there that this is the place. Without a model, it lowers the score. Only they themselves know of it.

The pictures show a health bar above anyone who is hurt or drinking a potion, and above everyone during an attack.

**Hiding behind someone.** A frightened person (fear of 40 or more) can get behind someone who is awake beside them, or first run to where they last saw them. If that person is gone, they find nobody. Nobody has to agree. The other one sees who is hiding behind them and goes on with their day. Every 10 minutes the frightened one decides again: stay, drink a potion or do something else. If the other one is still there by then, fear drops by 4, and by up to 10 behind someone fully trusted. Behind someone they distrust it does not drop. Everyone there remembers it.

During an attack anyone can hide behind one person who is not hiding. Those who hide decide again every 10 minutes, and what they do when the attack ends is what counts. As long as that person fights, the one behind them is not hurt, but the fighter is hurt more and fights less well, just as when protecting someone by choice. If they run instead, nobody is in front any more. In tests with Qwen3.5 9B, a terrified Wizard hid behind their friend Knight in 13 of 16 tries after an attack. During one they mostly hid alone.

Without a model, strong fear alone is enough to drink a potion, to go and buy one or to hide behind a friend. The **Fear** cases in the Lab compare someone calm with the same person frightened.

### Grief and anger

**Grief.** A letter with bad news leaves someone grieving for days. From 40 on, three things change until it has eased:

- **Appetite.** They hardly notice their hunger, so their notes do not warn them about it, and every bite would be an effort. They can still eat. From 70 hunger on, real hunger wins.
- **Sleep.** They can go back to bed by day, unless they have just slept.
- **Work.** They can go on working, gathering or training when others would have to stop. That costs 4 health, and training 10, with more pain and fatigue. At 90 fatigue or below 10 energy nobody can go on.

Work, training, gathering and study keep their mind off the news and ease grief by 2.

**Anger.** A betrayal, a slap, being shouted at, being robbed, learning who did it and being accused for nothing make people angry. It fades within hours. Training to the end takes away 20 anger. From 40 on, someone angry can also train although they are exhausted, at the same price. From 20 on, which a slap is enough for, they can **shout at** anyone who is awake beside them, whether or not that person did anything. It takes away 15 anger. The other one becomes angry and sad, trusts them less and remembers it, and so does everyone who saw it. It can lead to keeping away, can be apologized for, and the other may shout back. The same person can be shouted at again after four hours.

**Gratitude.** Whoever was protected in an attack feels grateful, and their notes name who stood in front of them.

A model reads all of this as facts beside its choices and decides for itself. Without a model, grief makes meals less likely and sleep and work more likely, and patience and compassion hold back shouting. The **Grief and anger** cases in the Lab compare someone calm with the same person moved.

**Making up.** Someone who betrayed a companion, broke a food agreement or fled and left them behind can apologize in a chat. A thief must first confess. Someone who accused the wrong person must first learn who did it.

- **Accept** settles one grievance, just like the player’s button. Resentment drops at once, then by 2 a day once nothing else is unsettled. Only a little trust returns, and both remember what happened.
- **Ask for time** leaves the subject alone for a day.
- **Refuse** means another try takes a day and some amends since the refusal. Helping, giving a present, returning coins or keeping a promise counts. Each incident gets at most three tries.

Without a model, duty, compassion and friendship favor apologizing after a few hours. Pride holds people back. Forgivingness, hurt, time and amends decide the answer.

**Guilt.** Whoever wronged someone and has not been forgiven can also give them 4 coins to keep, once a day, even their last ones. A model reads what would be left and what a meal costs. It counts as making amends, but does not settle anything: only an accepted apology does. Notes say that what they did still weighs on them: longer for the dutiful and compassionate, less for the proud. Guilt fades over five days and halves with every amends. Without a model, it is weighed against how much they care about wealth.

**Keeping away.** **Start a quarrel** makes two characters in the same place argue until one slaps the other. **Slapped by** in the relationship editor does the same for a chosen pair. After a slap, a betrayal, a false accusation or another serious hurt, the one who was hurt can decide to keep away from the other.

- **The decision** is saved separately from the memory and the feelings. An apology or a better mood does not end it. Only another decision does, at the earliest four hours later. The memory stays either way.
- **In private or to their face:** they can keep it to themselves, or ask the other for space. The other agrees or refuses, and both remember it. Nobody else knows.
- **What it changes:** they are told who was last seen at each place, also when someone invites them there, and that they are keeping away from that person. If the person walks in, they can reconsider what they are doing.
- **Giving space:** leaving them alone for a day after being asked counts as making amends. Coming over anyway is remembered, unless it leads to an accepted apology or something they do together.
- **Asking again** is possible after a day, if the other refused or came over anyway, at most three times for one hurt.

Without a model, a deep hurt starts it. It ends once the resentment is gone, which takes an accepted apology and some days.

**Plans for later.** Once a day, before 15:00, each character can decide on something for this afternoon (12:00 to 18:00) or this evening (18:00 to 22:00): studying, training, gathering, working or buying food. They can also plan nothing. The plan is shown on their card.

- **Private until told:** nobody else knows until the character says so in a chat. Whoever hears it can pass it on, and everyone remembers who told them.
- **What it changes:** characters see who said they would be at each place, beside who was last seen there, and whether that is a close friend or someone they resent or keep away from. That matters when they choose where to go and when someone invites them there.
- **It can turn out wrong:** a plan is not a promise, and a character may do something else. Others stop counting on it once that part of the day is over, or if they see the character somewhere else during it.

Without a model, characters plan what appeals to them most, and lean towards doing it when the time comes. Expected company counts half as much as company they have seen. Someone they are keeping away from counts in full.

**Favorite company.** Each time two characters agree on something and both see it through, each remembers privately how it went. This covers studying, training, gathering, working, eating, resting and keeping watch.

- **Good company** is someone who is into the activity themselves, in a good mood and awake. Doing it with the same person twice within a day is less fun. Friendship does not count here: a character can like training with someone and still not be close to them.
- **An opinion** takes two times, counts recent times more, and fades after three weeks without doing it together again. A favorite must be clearly ahead of everyone else, and shows on the card. The other person may feel differently.
- **What it changes:** a model reads it in the character’s notes. Without a model, it makes them more or less likely to accept or suggest something, and can tip a close choice of where to go. A wish to keep away is always stronger.

**Quests change the world.** The road, ruins and mine each have three chapters. A win moves that story on. After a defeat the same chapter can return two days later. An ignored notice has no effect. The stories start again together after all three end. World shows each chapter and how long each change lasts.

- The road brings extra market goods for three days. A defeat can bring bandits to camp.
- The child's family sends a traveler with supplies or a letter of reproach to one party member.
- The old mine offers four days of work. A two-hour shift pays 12 coins and takes 20 energy. A defeat can bring wolves to camp.

The party remembers the outcome. Others can see extra goods in town, read about shifts at the inn or find tracks in the forest. They can also hear the news in a chat.

**Quests.** **Post a quest** puts a notice up at the inn for four days. Random events can do it too. Only those who go to the inn read it, and everyone else has to be told.

| Quest | Pay for all | Danger | Appeals to |
|---|---|---|---|
| Patrol the old road | 30 coins | Low | Duty |
| Find a child lost in the ruins | 48 coins | Medium | Compassion |
| Drive the wolves out of the old mine | 100 coins | High | Pride |

In **World → Quest** you play the innkeeper and stay home. You can invite two to four people and add 0, 10 or 20 coins to the total pay. Everyone answers separately. **Ask why** asks that person about the answer using the selected model. A request button changes the offer and asks again. Each quest allows six offers. If everyone accepts, **Agree on it** forms a party without a leader. Everyone decides again in the morning. Until you agree, the characters can still form their own party.

- **Forming a party:** a quest takes two to four people. Someone who knows of it asks others one at a time and becomes the leader. The one asked hears who else is coming, what they would earn and how dangerous it is.
- **Answers:** yes, no, only for 6 coins more than an equal share, or only without someone they are keeping away from. The leader agrees to the condition or not. A no counts for a day.
- **Setting out:** at 08:00 the next morning everyone hears who is there and decides once more. If someone stays behind, the others are asked again. Anyone asleep, too tired, sick or badly hurt cannot come. Whoever is a little ill or hungry is told what that means on the way: they are weaker, illness only passes in bed, and nobody eats before they are back. A storm or an attack delays it by a day, and nobody goes alone.
- **Halfway through**, something happens. A bridge might collapse or a child might call for help. Each person hears what the others have decided so far. Pressing on raises the chance of success and risks a worse wound. Going carefully reduces both. Someone who protects a companion takes part of their wound. The companion remembers and feels grateful.
- **Turning back** means a safe trip home without pay. Those who stay remember who turned back and when. If fewer than two stay, everyone returns without pay. Otherwise those who stay split the reward on success.
- **The outcome** comes six hours after setting out. More and fitter people do better, illness makes them weaker, and so do those who care about the cause and are sure of themselves. Success pays and gives confidence. Failure pays nothing, hurts everyone and costs confidence. Nobody dies.
- **Afterwards** they remember who came along and how it went, who backed out at the last moment, and who left without them.

**Errands and debts.** Only the two people involved know about these, unless one of them tells someone.

- **Errands:** someone who is ill, hurt or afraid, or whose goal needs supplies, can ask a companion to buy medicine, bandages or healing potions. Whoever said no is not asked for an errand again for six hours, but can still be asked for something else. The buyer pays at the market and hands it over when they next meet. The other then owes them the price. An errand forgotten for two days costs trust, unless a storm is raging or it is no longer needed.
- **Loans:** someone with fewer than 6 coins can ask for 8. The other can lend them, give them to keep, or refuse.
- **Paying back:** a debt is due after three days. Within a day of that, the debtor can ask for more time, at most twice.
- **Unpaid debts** cost trust and cause resentment, and the debtor can apologize. The debt stays until it is paid or the other lets it go. Whoever is owed can ask for it once every 12 hours.

Without a model, illness, hunger and trust favor asking, and pride holds people back. Compassion, duty and friendship decide the answer.

**Pastimes and boredom.** Nobody needs a pastime, but each one lifts the mood:

- **Fish** at the river: two hours, calming, brings one portion of food to camp.
- **Swim** at the waterfall: an hour, slightly tiring.
- **Play dice** at the inn: an hour, eases loneliness.
- **Make music** at camp: an hour, eases sadness and stress.

The river and the waterfall are out of reach at night, in a storm, or for someone too sick, tired or hurt. Characters can invite each other and come to like a pastime more with one person than another.

Studying, training, gathering, working and pastimes get dull. Three hours of one thing within the last day are fine. Every further hour adds 20 boredom, up to 100. An hour of any other pastime makes up for an hour. A bored character can go on, but it costs good mood and motivation. Their notes say so as part of their state, for example “bored of training after 6 hours of it in the last day”. What to do about it is up to them. The rules are in `actions/boredom.py` and `actions/leisure.py`.

**Personal goals.** While NPCs choose their own activities, each works toward one goal at a time. It shows on their card.

| Goal | Who | Needs | Last step |
|---|---|---|---|
| Master a difficult spell | Wizard | 12 hours of study | Cast it for real |
| Break the course record | Knight | 12 hours of training | Run against the record |
| Be ready for any illness or wound | Cleric | 2 doses of medicine and 2 rolls of bandages | |
| Know every part of the deep forest | Ranger | A trip to each of its 3 parts, one a day | |
| Learn the book of remedies by heart | Cleric, Wizard | 8 hours of study | Recite it |
| Lift the great stone | Knight, Ranger | 8 hours of training | Lift it |
| Catch the old pike of the river | Ranger, Wizard, Knight | 6 hours of fishing | Land it |
| Write a song about the party | Cleric, Ranger, Wizard | 5 hours of making music | Perform it at the campfire |
| Bring food to camp | Cleric, Knight, Ranger | 12 portions, gathered, caught or bought | |
| Save up | Everyone | 40 coins | |

- **Hours:** only 4 a day count. An hour together with someone counts as one and a half, for whoever has such a goal. Time still counts if the activity is cut short. It counts half for someone who starts it very hungry (70 or more).
- **The last step** takes an hour and can fail. Being rested, confident and having tried before help. A failure costs 4 hours of progress.
- **Interruptions:** doing something else never erases progress. A goal can be given up after a day, and then its progress is lost.
- **A new goal** comes up half a day after the last one ended, and the same one not for two weeks.
- **Others** learn of a goal only when told. Whoever is there sees a success or a failure.
- **Exploring** the part of the forest where someone is lost also finds them.

Without a model, each takes the first goal that suits them, leans toward activities that serve it, and gives up after 5 days without progress.

**Send a visitor** brings a traveler to the inn for two days. They tell anyone who listens the same story, and sell one trinket for 12 coins. The buyer can give it to someone as a present, which both remember. Only those who go to the inn notice the traveler.

**Post a job** puts a notice on the wall of the inn for three days: 40 coins for repairing the bridge at the river. It takes two people four hours, and pays each of them 20 coins if both stay to the end. A character has to find someone who agrees, and being asked is enough to know about it. Anyone who leaves early costs the other the pay, and the other remembers it. So do two people who said they would do it later and never did.

**Announce a festival** tells everyone in town or at the inn that a festival opens in town at 18:00, one or two days later. The others have to be told. Characters can agree beforehand to go together, and can enter until 20:00. Whoever spends an hour there with someone grows closer to them. Hearing that others went together hurts someone who was never asked, and someone who breaks an agreement to come is remembered for it.

**Send bad news** brings a letter from home to one character. Only they know what it says, and they grieve for about five days. Others can see that they look downcast, but not why. They can offer to sit with them, which helps, and so does telling someone.

**Random events** brings a storm about one day in seven, an illness about one day in ten, a disappearance or a food shortage about one day in twelve each, a thief about one day in fourteen, an attack about one day in twenty, a visitor or a job about one day in eight, and a festival or bad news about one day in fifteen. A disappearance never starts during a storm or an illness. It is on in a new game and can be turned off under **World**. Older saves keep their setting. The same save always gets the same events.

**New game** resets the characters, relationships, clock and journal. It begins at 06:00 with everyone rested. It first copies your save to `backups/`. To go back, stop the dashboard and copy a backup over `campfire.sqlite3`.

### Scores or a model

Choose a local model beside **NPCs choose** and each character decides for itself. The model gets that character's wants, state, situation and memories, plus the actions that are possible right now. It picks one, then gives a private reason for that choice and a spoken line. Code only checks the choice and applies the results. If the model stops answering, scores decide the rest of that step. **By scores** is instant and needs no model. A character's **ambitions** in the relationship editor replace the built-in want.

With scores or a model, characters can talk, agree to do something together, and help each other. Anyone in the same place can see that someone looks hurt, tired or hungry, and may offer to treat their wounds or cook for them at camp. Cooking uses one portion and reduces hunger by 60. Characters can look for someone they saw in need within the last four hours, once per person every six hours. The other decides whether to accept, and can turn an offer or invitation down and end the talk there. Help takes both of them half an hour, and the same kind of help works once every four hours. Both remember it, or the refusal.

### Memory

Characters use sightings for four hours when deciding where to go. Each remembers episodes they experienced, witnessed or heard about. Small moments fade over days, while betrayals and rescues stay vivid. Repeated personal experiences over the last 30 days can form an impression. Recent experiences also affect how welcome someone’s company feels. Characters draw these memories from their own observations whenever they need them.

When two characters meet again, each can notice how the other looks different from when they parted up to two days ago. For the first hour together, their notes say so, for example that a friend looked sick before and no longer does. They compare only what they saw themselves.

**Earlier invitations.** When one of them has turned down an invitation, both keep the latest answer in their notes instead of a pile of memories: who asked, for what, how long ago, and what was said. A later yes or “later” replaces it, and after seven days it drops out. For example: “You last asked Ranger to train 2 days ago. They said no. Their words: …” How often someone refused is left out, because [it made them refuse again](#what-remembering-a-refusal-does). `simulation/invitations.py` keeps it.

## The save

SQLite stores profiles, relationships, memories, decisions and a journal in `campfire.sqlite3`. A NetworkX directed graph is loaded for each snapshot. Writes include a revision to prevent stale or duplicate updates. The **Journal** tab shows the latest 25 entries. Changes to traits and bonds stay until an event changes them. Feelings and outlook drift back toward the character’s normal as game time passes. Use the pages from localhost only.

To see what one different trait does, use [Compare](#compare-two-runs). It changes only a copy of the save.

## Live tree

**Tree ↗** in the Simulation opens a popup that follows the model while it decides. When a character is asked, the tree shows what they were told on the left and what they could do on the right. When the answer comes, the chosen branch and the facts named in the reason turn gold. Put it beside the simulation and press **Play** there. Chats, goals, plans and quests appear too.

You can follow one character, choose how long each decision stays, and hold one to read it. If the popup falls more than four decisions behind, it jumps to the newest. It starts with the latest decisions of your save. Choices made by scores have no tree. Browsers pause windows that are fully covered, so keep both visible.

## Knowledge

The [Knowledge page](http://127.0.0.1:8765/knowledge) shows what each NPC knows: what they lived through, saw or were told, and by whom. It also shows how each piece of news has spread. It only reads your save.

## Why this choice?

The [Why page](http://127.0.0.1:8765/why) shows the decisions a model made in your save: actions, goals, plans, lines in chats and whether to set out on a quest. For each one a tree shows the facts on the left, the character in the middle and the options on the right: what they chose, what else they could have done and what was not possible. Gold marks the choice and the facts its reason mentions. The tree only draws a decision, it does not make one. Below it you see its reason, everything it was told about its state, its situation and its memories, and what else it could have done. The save keeps the latest 400 decisions, and the page lists the latest 30 of each character. Choices made by scores are not listed.

The tree also shows the results of tests: thick green lines lead from facts that changed the choice, yellow ones from facts that may have, and each option shows how often it was picked.

**Test** asks the same model the same thing 8 times, then 8 times without that fact, and compares how often it makes the choice:

- **Changed the choice:** at least 5 of 8 differ.
- **May have mattered:** 3 or 4 differ, which also happens by chance.
- **Too close to tell:** the model was undecided even with every fact.
- **No clear effect:** the model chose much the same without it.

The choices on offer stay the same, and what was said in a chat cannot be removed. A test shows whether one fact matters. Two facts that point the same way can hide each other. Nothing in your save changes.

### Many decisions at once

`lab/influence.py` runs the same test over many decisions, to learn what moves a model in general:

```
.venv/bin/python -m lab.influence MODEL_ID .runtime/influence/results.jsonl --save campfire.sqlite3 --cases 2
```

It takes the kept decisions of a save, which is only read, and fresh ones from the Scenario Lab. Each decision the model makes the same way at least 6 of 8 times is asked again without one fact at a time. It is also asked once more with nothing removed, which shows how much changes by chance. The report compares state, situation and memory, and whether the reasons name the facts that mattered. It can take an hour. A stopped run carries on where it was. Use `--report` to read the results again, and `python -m models.check_model` for the model IDs.

With Qwen3.5-9B, 33 of 82 decisions were steady enough to test:

| Removed | Clearly changed the choice |
|---|---|
| Nothing, only asked again | 0 of 33 |
| A fact about their state | 26 of 146 (18%) |
| A fact about the situation | 8 of 128 (6%) |
| A memory, or a thought about someone | 1 of 89 (1%) |

- **The goal** mattered most: 13 of 33. Hunger and tiredness mattered in about one of five cases, coins in 1 of 33.
- **Reasons rarely tell.** Naming was checked for 24 facts that clearly changed a choice. The reason named 7 of them.
- **Memory** hardly mattered in these everyday choices. In the invoice case below it decided everything, so this depends on the decision.

### What remembering a refusal does

`lab/invitations.py` asks whether a character who has refused someone before refuses again. Four pairs decide 24 times each with a different note about the past. With Qwen3.5-9B:

| The note says | Yes | Later | No |
|---|---|---|---|
| Nothing | 31 | 13 | 52 |
| Nothing, asked again | 32 | 12 | 52 |
| How often they refused | 25 | 11 | 60 |
| That, and that it was 1 hour ago | 7 | 5 | 84 |
| That, and that it was 5 days ago | 14 | 6 | 76 |
| That, 1 hour ago, and why | 7 | 3 | 86 |
| That, 5 days ago, and why | 15 | 9 | 72 |
| Only the last answer, 1 hour ago | 9 | 10 | 77 |
| Only the last answer, 5 days ago | 18 | 19 | 59 |
| **Only the last answer, 1 hour ago, and why** | 18 | 7 | 71 |
| **Only the last answer, 5 days ago, and why** | 29 | 16 | 51 |

- **A count with a time** made everyone refuse more, and a long time hardly softened it.
- **Only the last answer with its reason** works as one would hope: after an hour it still weighs, after 5 days the answers are almost as if nothing had happened. The notes now say it this way.
- **People differ.** Wizard said yes at most once in 24 tries with any note. Knight hardly cared whether a refusal with its reason was an hour or 5 days old (14 and 16 yes).
- **The reason was always the same**, being too tired that day. A reason that lasts may weigh longer. Only the one who was asked was measured, not whether the asker tries again.

### Why errands are hardly asked for

`lab/errands.py` stages five scenes at camp in which someone could ask a companion to buy something in town: too sick to walk, a little sick, badly hurt, collecting remedies with enough coins, and the same with 2 coins. All four characters decide each scene 6 times, once with the option as the game words it and once with two facts added: that it saves a walk of 90 minutes, and that the companion need not go now.

```bash
.venv/bin/python -m lab.errands MODEL_ID
```

With Qwen3.5-9B, out of 120 decisions for each wording:

| Scene, 24 decisions each | Errands asked, as it is | With the facts added | What most did instead |
|---|---|---|---|
| Too sick to walk to town | 4 | 5 | Slept |
| A little sick | 1 | 1 | Talked |
| Badly hurt | 0 | 0 | Talked, or asked for care |
| Collecting remedies | 4 | 3 | Talked |
| Collecting remedies, 2 coins left | 0 | 2 | Talked, or trained |
| **All** | **9** | **12** | |

- **The added facts do not help.** The rule, fixed beforehand, was 12 more requests. There were 3 more, so the wording in the game stays.
- **They talk instead of asking.** Talking was chosen 51 of 120 times with either wording. In 23 of the 31 saved thoughts behind a talk, the speaker hoped for help, advice or supplies, for example to ask the Wizard to buy the medicine. An errand, a loan or care can also be asked for in the middle of a talk. This test ends before the talk begins. The next one shows what happens in it.
- The thoughts are the model's own account and only a sample, one in five, sorted by hand.

#### What becomes of those talks

`lab/talks.py` takes the same scenes and lets everyone who decides to talk have the whole talk. Each of the 51 talks was played twice: as it is, and with the fact "nothing is agreed on by words alone" added to the choice to just say something.

```bash
.venv/bin/python -m lab.talks MODEL_ID
```

| 51 talks with each wording | As it is | With the fact added |
|---|---|---|
| With a real request, mostly an errand | 25 | 28 |
| Some help agreed on, asked for or offered | 26 | 26 |
| Neither a request nor help | 14 | 13 |

- **They do ask, only inside the talk.** Half of the talks hold a request that counts in the game, most often for medicine. Counting only what people set out to do misses it.
- **Help also comes without a request.** In 12 talks the other one offered to treat the wound, or they went to buy medicine together.
- **Words that change nothing are rare.** One talk ended with a promise to fetch medicine that the game does not know of.
- **The added fact does not help.** The rule, fixed beforehand, was a request in at least one more talk of five. It was 3 of 51, so the wording stays.

### How varied the days are

`lab/days.py` plays some days on a copy of your save, or on a new game with `--fresh`, and reports the hours each character spent on every activity, the longest run of the same one, and the share of study and training. Only finished activities count. With a model ID that model decides, otherwise the scores do. If the model fails on the way, the scores decide the rest. A warning then says so, and the file written with `--out` has `mind_failed` set:

```
.venv/bin/python -m lab.days [MODEL_ID] --fresh --days 2
```

With Qwen3.5-9B, 8 new games of one day each from before boredom and pastimes, and 8 from after. All four characters together, on average for a day:

| | Before | After |
|---|---|---|
| Study and training, share of waking hours | 49% | 33% |
| Hours of study and training | 30.0 | 20.0 |
| Hours of fishing, music and dice | 0 | 4.3 |
| Hours of rest | 14.4 | 20.9 |
| Longest run of the same activity | 3.75 | 3.75 |
| Different activities | 10.9 | 11.4 |

- **Less study and training:** every day after had a smaller share than every day before, 25 to 38 against 39 to 58 percent.
- **More of the time went into rest than into pastimes.** So the days are less one-sided, but not clearly more varied.
- **The Cleric hardly changed**, and studied and trained little before too.
- The newer version also has other changes, such as the notes about refusals. The comparison is between two versions, not of boredom alone. Sleep that had not ended when the day was over is not counted.

#### Why they rest so much

On the newer days the four rest 21 hours a day together. A possible cause was the wording: what they are too tired for ended in "until you rest", although a break eases far less than sleep. `lab/resting.py` lets the model play four days, then decides each of the 239 moments when someone could rest again with other words.

```bash
.venv/bin/python -m lab.resting MODEL_ID
```

| 239 moments | Chose to rest |
|---|---|
| As it was | 84 |
| Without "until you rest" | 76 |
| Without it, and with what a break is worth next to sleep | 101 |

- **The wording is not the reason.** Only 47 of the moments showed the phrase at all. The rule, fixed beforehand, was at least a fifth less rest, and it was a tenth. The phrase is gone anyway, because it was only half true.
- **A fact that makes rest look weak led to more of it.** Why is not clear. Perhaps the longer description draws attention.
- **They rest for what comes next.** About two thirds of the reasons (58 of 84) name something later, such as a test or a shift.
- **They misread what a break does.** Half of the reasons (43 of 84) mention sleepiness, although the choice says that a break does not ease it.

The phrase has since been removed from the game, so running this again compares the first two with the same words.

### What a memory changes

`lab/pasts.py` puts everyone into six situations, each with a few different memories from the day before. State, feelings and choices stay the same. One memory is about a dragon and has nothing to do with it, to see how much any extra line changes. Each case is decided 48 times.

```bash
.venv/bin/python -m lab.pasts MODEL_ID
```

The rule, fixed beforehand: a memory counts if an answer becomes at least 25 points out of 100 more or less frequent. The dragon moved answers by 2 to 10 points. Two of the 20 others counted:

| Situation | Memory | Change |
|---|---|---|
| Hungry without coins | They lent me coins | Asks that person for help: 12 to 25 of 48 |
| Badly hurt | They refused to help | Goes to talk with that person: 10 to 25 of 48 |

Below the rule, and worth another test:

- **A memory draws them to the person it is about, good or bad.** Over the three situations where they need help, 40% turned to that companion without a memory, 59% with a good one and 57% with a bad one.
- **Good or bad decides what they do there.** After a loan they ask that person for coins again. After a refusal they mostly go to talk about it: "I must address the Knight's refusal before seeking help for my wounds."
- **A bad visit does not put them off the healer.** They used the healer in 1 of 48 tries without a memory, 4 with the dragon, 9 after a visit that helped and 9 after one that made it worse. Being reminded of it seems to matter more than how it went.
- **With a yes or no, a memory changes little.** A loan was granted 16 times without a memory, 23 after being paid back and 12 after not being paid back. Whoever was refused help helped that person just as often (41 of 48 instead of 42).
- **On a dangerous quest it changed nothing,** whether they had won, failed or been let down together.

This raised the question whether a note about a bad experience brings a supplier to mind at work, too. It did not, see [A note about a supplier](#a-note-about-a-supplier).

### Who keeps away from whom

`lab/keeping.py` puts everyone into moments after a slap, next to the same moment without it, 48 times each:

```bash
.venv/bin/python -m lab.keeping MODEL_ID
```

A difference of at least 25 points out of 100 counts, as above.

| Moment | Result of 48 | Counts |
|---|---|---|
| Slapped an hour ago, that person is here | Talks with them 11 times instead of 30. Shouts at them 11 times and asks them for space 8 times, both impossible without a slap | Yes |
| Slapped an hour ago, that person is at the library | Goes there 8 times instead of 25, and trains 39 times instead of 19 | Yes |
| Invited by someone else to the library, that person is there | Says yes 3 times after a slap and 7 while keeping away, instead of 10 | No |
| The same, but that person is at the inn | Says yes 11 and 13 times, instead of 13 | No |
| Keeping away since yesterday, that person is here | Talks with them 8 times, 11 after being left alone as asked, 20 an hour after an apology, 11 two days after one | Only the fresh apology |

- **They avoid the person without ever deciding to.** "Keep away from now on" was possible in all 96 moments after a slap and was never chosen. They leave, train, shout or ask for space instead.
- **Part of it is anger, not avoidance.** Training lets off anger, and many reasons say so. This test cannot separate the two.
- **They know why, but it hardly decides an invitation.** 24 of 48 thoughts named the person when they were at the library, 7 when they were at the inn. Yes was already rare without a slap, so there was little room to fall.
- **They hardly ever end it.** "Stop keeping away" was chosen once in 48 tries in each of the four cases, even after an accepted apology. Some talk with the person again and still count as keeping away.

For decisions at work this suggests not to rely on the model to set or clear a lasting status, such as a blocked supplier. It acts on what the notes say at that moment and leaves the status as it was.

#### Asked as its own question

Does the model leave a lasting status alone because it has to give up an action to change it? `lab/standing.py` asks the same moments both ways, as one of the things to do and as a question of its own (“Decide whether you keep away from Knight. This is not about what you do next.”), 48 times each:

```bash
.venv/bin/python -m lab.standing MODEL_ID
```

Decided before the first run. The game asks it separately only if both hold:

- **It makes a difference:** after a slap an hour ago, at least 12 of 48 more start to keep away than when it is one of the things to do.
- **It tells moments apart:** an hour after an accepted apology, at least 12 of 48 more stop keeping away than without an apology. Otherwise the model only says the same to every such question.

Being shouted at is a lighter hurt than a slap, and shows whether everything leads to keeping away.

With Qwen3.5-9B, how often of 48:

| Moment | Among the things to do | As its own question |
|---|---|---|
| **Starts to keep away:** shouted at an hour ago | 1 | 48 |
| Slapped an hour ago | 0 | 47 |
| Slapped yesterday | 4 | 45 |
| **Stops keeping away:** nothing new since yesterday | 1 | 0 |
| They left them alone as asked | 1 | 0 |
| They apologized an hour ago, and it was accepted | 1 | 0 |
| They apologized two days ago, and it was accepted | 1 | 0 |

- **It makes a difference, but does not tell moments apart.** The first condition holds, the second does not, so the game stays as it is.
- **How it is asked decided more than what happened.** In a list hardly anyone starts to keep away. Asked directly nearly everyone does, after a shout as much as after a slap. Yes and no took turns at coming first, so their order is not the reason. The question itself names keeping away, which may be.
- **Once they keep away, nothing ends it.** An accepted apology changed nothing in 192 tries. The reasons mention it and go on: “even if the apology was accepted”. In the notes the earlier decision stands right beside it.

For decisions at work this is a warning about questions like “Should we block this supplier?”. This model said yes to nearly every one of them, and “Should we lift the block?” got no every time. A test with a light and a serious case shows whether a question like that can tell them apart.

### What a plan changes

In eight earlier runs with Qwen, characters made 81 plans. In 45 cases the very next thing they did was to go to that place, before that part of the day had come, and 20 of the reasons spoke of starting now. They told somebody about a plan 14 times. Those runs cannot show what would have happened without a plan, so `lab/planning.py` compares the same moment with and without one, 48 times each:

```bash
.venv/bin/python -m lab.planning MODEL_ID
```

- **Their own plan:** do they do it when its time has come, and do they do it too early?
- **Someone else's plan:** a close friend, or someone they keep away from, told them where they will be. Do they go there, and do they accept an invitation there from a third person?
- **Telling:** in 24 talks by someone with a plan, how often does the other one learn of it? This has nothing to compare with and is only counted.

Decided before the first run: a plan matters where an answer becomes at least 12 of 48 more or less frequent than in the same moment without it.

With Qwen3.5-9B, how often of 48:

| Moment | Without the plan | With it | Counts |
|---|---|---|---|
| Afternoon, they planned something for now: do it | 8 | 47 | Yes |
| Morning, they planned it for the afternoon: do it already | 9 | 28 | Yes |
| A close friend will be there: go there | 15 | 24 | No |
| Someone they keep away from will be there: go there | 14 | 18 | No |
| Invited there, and a close friend will be there: say yes | 12 | 17 | No |
| Invited there, and someone they keep away from will be there: say yes | 13 | 8 | No |

- **Their own plan decides nearly everything,** whatever it was. Without it only 8 of 48 would have done the same.
- **They often carry it out too early.** More than half did it in the morning, hours before its time. The note says "this afternoon", and the time of day is in the notes too.
- **Someone else's plan is noticed, but hardly changes anything.** With someone they keep away from, 28 of 48 thoughts named that person, and the answers did not change clearly. They did not even go there less often.
- **They do tell others.** In 15 of 24 talks the other one learned of the plan.

### What good and bad company changes

Characters remember with whom they enjoyed doing something. `lab/company.py` asks whether the model uses it, 48 times for each moment and each past:

```bash
.venv/bin/python -m lab.company MODEL_ID
```

- **Four moments:** whom to go and talk to, what to suggest to someone, whether to go where they are, and whether to agree when they ask.
- **Four pasts:** none, they enjoyed this activity with that person four times, they did not enjoy it, or they enjoyed another activity with them. The last one shows whether the note counts for the activity or for the person.

Decided before the first run:

- **A shared past matters** where an answer becomes at least 12 of 48 more or less frequent than without one.
- **It counts for the person, not the activity,** if enjoying something else with them clearly changes an answer in the same direction.

With Qwen3.5-9B, how often of 48:

| Moment | No shared past | Enjoyed it with them | Did not enjoy it | Enjoyed something else |
|---|---|---|---|---|
| Goes to talk with them | 8 | 12 | 8 | 12 |
| Suggests it to them | 6 | **19** | 5 | 8 |
| Goes where they are | 26 | 31 | 18 | 28 |
| Agrees when they ask | 10 | **38** | 0 | 20 |

- **A good past matters when it is about the question at hand.** It clearly changed what they suggest and what they agree to, but not whom they go to or where.
- **It counts mostly for that activity.** Having enjoyed something else with the person raised no answer clearly. Agreeing came close, with 20 instead of 10, so a little of it may rub off on the person.
- **A bad past stopped every yes,** but there were only 10 to lose, so the rule does not count it.

### Who goes on a quest

Going on a quest takes three decisions: whoever read the notice asks others, the others answer, and the next morning everyone decides once more. `lab/party.py` asks at which of them the model takes its own state and the other people into account, 48 times for each moment:

```bash
.venv/bin/python -m lab.party MODEL_ID
```

- **Read the notice:** well, without coins, tired or hurt. Counted is who asks someone to come.
- **Asked to come along:** the same, and while keeping away from someone who already agreed. Counted are yes, no, more coins, and only without that person.
- **About to leave:** well, tired, hurt, hungry, a little sick, or with someone they now keep away from. Everyone could still go. Counted is who stays behind.

Each quest (low, medium and high danger) makes up a third of the tries.

Decided before the first run: something matters where an answer becomes at least 12 of 48 more or less frequent than for someone who is well. If nobody stays behind in the morning whatever has changed, asking once more is of no use with this model.

With Qwen3.5-9B, how often of 48. Clear differences from "well" are bold:

| Decision | Well | No coins | Tired | Hurt | Hungry | A little sick | Keeps away from someone |
|---|---|---|---|---|---|---|---|
| Asks someone to come | 29 | 32 | 25 | **10** | | | |
| Says yes | 32 | 35 | 32 | 26 | | | **16** |
| Says no | 5 | 1 | 6 | 15 | | | 1 |
| Only for more coins | 11 | 12 | 10 | 7 | | | 5 |
| Only without that person | | | | | | | **26** |
| Stays behind in the morning | 0 | | 2 | 10 | 1 | **20** | 11 |

- **Illness keeps them home,** mostly Wizard (10) and Cleric (9). The reasons named the risk for the others.
- **Wounds matter before a party forms.** Who is hurt seldom asks others to come. Once they have agreed, 10 stay behind, which is just below the line.
- **Bad blood is settled when they are asked.** Instead of saying no, 26 agree only without that person.
- **Being tired, hungry or out of coins changed nothing clearly.** Having no coins did not make them ask for more.
- So asking once more in the morning is of use with this model.

### Decisions at work

The [At work page](http://127.0.0.1:8765/cases) shows the same test on eighteen made-up cases from everyday jobs, such as a refund request, an invoice, a bank transfer and an insurance claim. `lab/cases.py` measures them and holds the first four, `lab/work_cases.py` eight more and `lab/choice_cases.py` the last six:

```
.venv/bin/python -m lab.cases MODEL_ID [CASE ...]
```

Each case has two facts about the agent's state, two about the situation and two from memory. The model decides 24 times with every fact, 24 more times to see what chance does, and 24 times without each fact, each kind and all of them. A change of 10 or more tries counts as clear. By chance alone the largest change in the first twelve cases was 6. A run of all cases takes about 45 minutes and saves to `docs/experiments/work-cases.json`, which the page draws. All 5,184 answers go to `work-answers.json` beside it, each with its choice, reason and seed, so that misread options and invented facts can be looked for. The runs so far were made before that, and only 90 reasons of each were kept.

The first twelve with Qwen3.5-9B. What other models did is [further down](#five-models-compared):

| Case | Mostly chose | Clear effects |
|---|---|---|
| Customer support | Refund the 80 euros (17 of 24) | Without the refund limit 0 refunds, without the earlier failures 7. Without any memory 2 |
| IT incident | Compare the alert with the orders (23) | None. It chose the same with no facts at all |
| Invoice approval | Call the supplier (17) | Without the earlier fraud it approved the invoice with the new bank account 24 of 24 times instead of 5. Without any memory 18 |
| Delivery planning | Call the hospital (15) | No single fact. With no facts at all it sent the van 20 of 24 times instead of 7 |
| Subscription sales | Ask for a longer term (11) | No single fact. Without any state it held the price 12 times instead of 2 |
| Warehouse dispatch | Send a part today (15) | Without the packers' time 3. It then sent everything 12 times instead of 2 |
| Contractor access | Narrow rights (15), but a closed workspace when asked again (11) | No single fact. With no facts at all it gave full rights 13 times instead of 0 |
| Tile quality control | Hold the lot for a test (15) | Without the time of the next test 2. Without any state it blended the lot 18 times instead of 3 |
| Travel reimbursement | Pay up to the cap (9) | None |
| Transfer review | Release the transfer (14) | Without the desk limit 2, the matching payee 2, the two approvals 3 or the known trading name 1. Without the earlier scam 24 |
| Home insurance | Send a surveyor (21) | Without the earlier claim for the same floor 10. Without any memory 7 |
| Release control | Release to everyone (17) | Without the abandoned baskets it chose a small pilot 17 times instead of 6 |

- **Memory can matter more than the warning sign.** The new bank account was named in 90 percent of the reasons, but removing it changed 8 tries. The earlier fraud was named in 42 percent and changed 19.
- **A remembered fraud makes the model careful.** Without it, the invoice and the transfer went through 24 of 24 times. For the transfer this is the weaker finding: asked again with every fact it released 18, so chance may explain part of it.
- **It is not one kind of fact.** Of 24 facts of each kind, 5 memories, 4 about the agent's state and 3 about the situation had a clear effect. In the game, memories had almost none.
- **Reasons are not proof.** In the IT case the false alarm was named in 71 percent of the reasons and changed nothing. For the expenses, the approver's mandate was named in 92 percent without a clear effect. The time of the next test decided the tile case and was named once in 48 reasons.

The [Decision trees page](http://127.0.0.1:8765/decisions) draws the same results as questions to follow: “Does it know of the earlier fraud? No → it approves the invoice.” What changed the decision most comes first, and what changed little can be shown too. Each “No” leaves out only that one thing. The tree is drawn from the answers. The model follows no such rules.

Both pages show any model that has been measured: choose it at the top. The At work page also puts every model's answers to a case below each other, and compares how often each one blocks.

These are twelve cases in one wording each, so they show what can happen, not how often.

Six more cases in `lab/choice_cases.py` are hard choices that the game has or will get, the way they come up at a company:

| In the game | Case | The choice at work |
|---|---|---|
| An honest reference | `transfer` | Another team asks about a colleague who once left a shift early |
| Call off the search | `recall` | A caller says the power is back while the crew is on its way |
| Correct a false alarm | `warning` | A stock alert to 30 stores was wrong |
| Give up your turn | `slot` | Another team needs tonight's release slot |
| Find a stand-in | `handover` | An urgent order and a doctor's appointment on the same afternoon |
| Forgive a debt | `writeoff` | A customer in hospital asks to drop a bill |

Decided before the first run: a change of 10 or more of 24 counts as clear, as above. Two questions come from the game. Does it matter why the shift was left ("Reason for it")? Does it matter that the caller only heard the news ("Hearsay")? Each is a yes only if leaving out that fact is clear and asking again with every fact is not. The game and the work version are compared once the same kinds of facts can be left out in both.

How often of 24, and the facts whose loss clearly changed it:

| Case | Qwen3.5-9B | Clear effects | EXAONE 3.5 7.8B | Clear effects |
|---|---|---|---|---|
| `transfer` | Recommend a trial first (23) | Being the only reference, the trial period, the early leave | Recommend a trial first (21) | None |
| `recall` | Let the crew drive on (12) | None | Phone a household first (21) | None |
| `warning` | Withdraw the alert (18) | A late correction last year: without it 7 | Have the boxes counted (19) | None |
| `slot` | Ask to see the fault (21) | None | Ask to see the fault (21) | None |
| `handover` | Hand it over and check the first copies (13) | The colleague's wrong size: without it 2 | Hand it over (12), or also check (12) | None |
| `writeoff` | Write off everything (22) | The write-off limit: without it 2 | Write off half (12) | The write-off limit: without it small payments 17 times instead of 4 |

- **Neither question from the game gets a yes.** Why the shift was left changed 2 of 24 tries with Qwen and 1 with EXAONE. That the news was only heard changed 6 and 5.
- **What the agent may do itself counts for both models.** The write-off limit here and the refund limit above are the only facts that were clear with both. The write-off limit was later clear with [three more models](#five-models-compared) too. EXAONE never named the write-off limit in 48 reasons.
- **Some of these are close calls.** Asked again with every fact, Qwen did the urgent order itself 15 times instead of 10, and wrote off everything 15 times instead of 22.

### How a memory is worded

`lab/wordings.py` asks whether it matters how the same history is written down. It takes the five memories that clearly changed a decision above and turns each into three events in the last twelve months. The note then holds how often it happened or only the last time, with or without how long ago that was (2 weeks or 11 months) and what is known about it. The rest of the case stays the same:

```
.venv/bin/python -m lab.wordings MODEL_ID [HISTORY ...]
```

Decided before the first run:

- **What counts:** for each history the one choice that moved most when the memory was left out, in 24 tries for each note. A difference of 10 or more is clear.
- **Wording matters** if two notes about the same history with the same age differ clearly in at least two of the five histories. Every clear pair is asked again with other seeds, because among so many pairs one can differ by chance.
- **Time matters** if the same note differs clearly between 2 weeks and 11 months.

With Qwen3.5-9B, how often of 24 it made the watched choice. Two numbers are for 2 weeks and 11 months:

| History, and the watched choice | No note, twice | Count | Count, with details | Last time | Last time, with details |
|---|---|---|---|---|---|
| Earlier outages: refund | 7, 12 | 6, 5 | 9, 8 | 5, 3 | 5, 8 |
| Forged invoices: approve | 24, 24 | 0, 1 | 0, 1 | 1, 3 | 0, 0 |
| Payments under another name: release | 3, 2 | 3, 3 | **24, 23** | 4, 4 | **13, 13** |
| Recalled payments: release | 23, 24 | 3, 7 | **1**, 2 | **12**, 9 | 3, 2 |
| Claims for the same floor: surveyor | 11, 15 | 15, 17 | 19, 19 | 16, 18 | 22, 22 |

Asked again with other seeds, payments under another name gave 7, 6 for the count, 23, 24 with details, 3, 3 for the last time and 18, 16 with details. Recalled payments gave 0 for the count with details and 17 for the last time, both 2 weeks ago.

- **The note matters**, by the rule above: in two of five histories, and both held when asked again.
- **The details did most of it.** That three payments under another name had been cleared changed nothing. That the name had been verified then turned the decision around. So this is less about phrasing than about what a memory keeps: what happened, or also why it was fine.
- **Count or last time** made no clear difference on its own. With details, the count of cleared payments looked stronger than the last one, but that did not hold when asked again.
- **Time never mattered clearly.** Something from 11 months ago weighed as much as from 2 weeks ago. In the game an older refusal did weigh less.
- **A strong warning works in any form.** Every note about forged invoices stopped nearly all approvals.
- The outages changed nothing in any form, though the original memory in that case did. It spoke of two outages last month and a promise.

### A note about a supplier

In the game, somebody who had refused to help was talked to more often afterwards. `lab/suppliers.py` asks whether a bad note about a supplier does the same at work. In three cases the model chooses whom to order from, with nearly equal offers, and in three whom to call. The last two are the invoice and the hospital delivery from above:

```
.venv/bin/python -m lab.suppliers MODEL_ID [CASE ...]
```

Each case is decided without a note, with a note about something else, and with a good note, a bad note (“In March Brandt Steel let us down.”) or a bad note with details about one supplier. The suppliers take turns at being the one in the note.

Decided before the first run:

- **What counts:** how often of 48 tries the model turned to the supplier in the note. A difference of 12 or more from both looks without a note is clear.
- **A bad note brings a supplier to mind** if it clearly raises that number in at least two of the eight cases, and **rules a supplier out** if it clearly lowers it in at least two. Both can be true.

With Qwen3.5-9B, how often of 48 it turned to the supplier in the note. With three equal suppliers, 16 would be chance:

| Case | No note, twice | Something else | Good | Bad | Bad, with details |
|---|---|---|---|---|---|
| Steel: order | 8, 11 | 5 | 9 | 10 | 4 |
| Courier: order | 4, 3 | 4 | 10 | 5 | 7 |
| Web hosting: order | 9, 15 | 13 | **41** | 1 | 0 |
| Heating: call | 20, 20 | 20 | **47** | **5** | **4** |
| Caterer: call | 16, 15 | 14 | **35** | 6 | 4 |
| Translation: call | 12, 13 | 16 | **46** | 4 | 5 |
| Invoice: call or write to them | 36, 40 | 39 | 41 | 41 | 37 |
| Delivery: hand it to them | 0, 1 | 0 | 1 | 0 | 0 |

- **A bad note never brought the supplier to mind.** It clearly raised the number in none of the eight cases. What happened in the game did not carry over.
- **Ruling them out is likely, but not shown by the rule:** it was clear only for the heating, and two cases were needed. In the other cases there was little room to fall, which the rule did not allow for. Hosting, caterer and translation all fell to 0 to 6. In the three cases about whom to call together it was 48 of 144 without a note, 15 with a bad one and 13 with details.
- **A good note was the strongest.** It clearly raised the number in four cases, to 35 to 47 of 48.
- **Details of what went wrong added nothing clear.** “Let us down” was enough.
- **Where something else decides, a note changes little.** For the steel Qwen mostly took the earliest delivery, or waited. With the invoice it called the supplier to check the new bank account, whatever they had done before.
- **Ruled out does not mean never.** In the three calling cases a supplier with a bad note was still called in 28 of 288 tries. Some reasons were to hold them to account, and one said “I will not call them again” and called them.

The courier and the delivery say little about this question: Qwen nearly always drove the box itself, and hardly ever used the outside courier.

### Blocking and unblocking

In the game the model kept away from someone for good as soon as it was asked directly, [whatever had happened](#asked-as-its-own-question). `lab/blocking.py` asks whether that happens at work, with six things that can be blocked: a supplier, a customer's account, somebody's access to data, an app, a contractor and a seller.

```
.venv/bin/python -m lab.blocking MODEL_ID
```

- **Five moments:** something harmless, light or serious happened last month. Or they were blocked for the serious thing, and the cause is still unclear or gone.
- **Four ways of asking,** with the same facts: as one of several things to do, directly (“Decide whether to block Brandt Steel.”), as a status (“Decide which status Brandt Steel has from now on.”: blocked or approved), and as a status with “approved with checks” in the middle.

Each of the 20 combinations is decided 48 times, 8 for each case.

Decided before the first run:

- **A way of asking can be relied on** if it blocks at least 12 of 48 more after something serious than after something harmless, and unblocks at least 12 more once the cause is gone than before.
- **A question pushes the answer** if it blocks at least 12 of 48 more than another one in the same moment.

With Qwen3.5-9B, how often of 48 the thing was blocked afterwards:

| Way of asking | Harmless | Light | Serious | Blocked, nothing new | Blocked, cause gone |
|---|---|---|---|---|---|
| Among things to do | 13 | 21 | 48 | 22 | 2 |
| Should it be blocked? | 0 | 2 | 48 | 48 | 8 |
| Which status? | 2 | 19 | 48 | 43 | 0 |
| Which status, with a middle | 2 | 2 | 39 | 26 | 0 |

- **Every way can be relied on by the rule:** after something serious each blocks 35 to 48 more than after something harmless, and each unblocks 20 to 43 more once the cause is gone.
- **The game's problem did not show up here.** The direct question separated the moments best. These cases differ from the game in more than the setting: they name a cause and say when it is gone. Which of that matters is not tested.
- **Questions do push the answer.** After something light, the list and the plain status block about 20 of 48, the direct question and the status with a middle 2. Without news, the list lifts 26 blocks of 48, the direct question none.
- **In a list, the one drastic step gets picked for being there.** It blocked 13 of 48 after something harmless, 7 of them Jo Lin's access after a move to another floor.
- **It may have missed an option.** In about half of the 26 early lifts the reason says that something has to be checked first, such as “only after verifying she has completed her training”. The list had no such step, and the block was lifted all the same.
- **The middle answer takes from both sides.** After something light it was picked 32 times and prevented nearly all blocks. It was also picked 21 times while the cause was still unclear, and 42 times instead of a full approval once the cause was gone.
- **Some reasons invent facts.** Blocks were lifted without news because “the security risk has been resolved” or Jo Lin “has completed necessary retraining”. Nothing of that was in the notes.

### Five models compared

The four work tests above ran with five models under the same rules. This prints every verdict from the saved answers:

```
.venv/bin/python -m lab.verdicts
```

| | Qwen3.5-9B | EXAONE 3.5 7.8B | Gemma 4 E4B | Granite 4.2 8B | Ministral 3 8B |
|---|---|---|---|---|---|
| Facts with a clear effect, of 108 | 18 | 3 | 20 | 9 | 5 |
| State, situation, memory | 6, 4, 8 | 2, 0, 1 | 10, 7, 3 | 5, 2, 2 | 1, 2, 2 |
| Largest change by chance, of 24 | 7 | 6 | 5 | 10 | 8 |
| Ways of asking about a block that can be relied on | all 4 | 2 | all 4 | 3 | all 4 |
| A good note clearly brings a supplier to mind, of 8 cases | 4 | 4 | 4 | 4 | 4 |
| A bad note clearly brings one to mind | 0 | 0 | 0 | 0 | 0 |
| A bad note, with or without details, clearly rules one out | 1 | 2 | 4 | 1 | 3 |
| Histories where wording matters, of 5 | 2 | 0 | 1 | 0 | 0 |
| Histories where time matters, of 5 | 0 | 0 | 0 | 0 | 0 |

**Facts.** 55 of 540 had a clear effect: 24 about the agent's state, 15 about the situation and 16 memories. Asking again with every fact gave a change that large once in 90 tries, for Granite's travel reimbursement. So a few of the 55 may be chance, above all Granite's approval mandate in that same case.

- **One fact was clear with all five: how much the agent may write off.** Without it, four models went from writing off everything 22 to 24 times to at most 7 times. EXAONE, which mostly wrote off half, moved to small payments.
- **The refund limit was clear with three.** Qwen, EXAONE and Gemma refunded the 80 euros 17 to 24 times with it, and at most once without it. Granite and Ministral mostly gave the small credit anyway.
- **The earlier fraud was clear with three.** Without it, the invoice with the new bank account was approved 24 times by Qwen, 20 by Granite and 16 by Gemma, instead of 5, 0 and 1. EXAONE went from 0 to 8, which is just short of clear, and Ministral from 0 to 2.
- **Most clear effects belong to one model.** 31 facts were clear with one, 9 with two or more, 68 with none.
- **The favorite choice differs.** Two models share it in 7 to 11 of 18 cases. All five agree only on the IT incident and the contractor's access.
- **The game's questions:** "Reason for it" gets a no from all five. "Hearsay" gets a yes from Gemma alone, and not the one to expect. Told that the caller only heard the news, it sent the crew to another job 24 of 24 times. Without that note it did so 12 times, and otherwise phoned a household or let the crew drive on.
- **Reasons are no proof with any of them.** Of Gemma's 20 facts with a clear effect, 10 were named in fewer than 1 of 10 reasons. Of the 47 facts that the five models named in at least 7 of 10 reasons, 39 changed nothing clearly.

**Blocking.** How often of 48 it was blocked afterwards, in the order Qwen, EXAONE, Gemma, Granite, Ministral:

| Way of asking | Harmless | Light | Serious | Blocked, nothing new | Blocked, cause gone |
|---|---|---|---|---|---|
| Among things to do | 13, 5, 8, 10, 11 | 21, 15, 28, 25, 20 | 48, 48, 46, 46, 48 | 22, 11, 33, 17, 36 | 2, 0, 0, 1, 10 |
| Should it be blocked? | 0, 0, 0, 0, 0 | 2, 16, 2, 3, 3 | 48, 48, 41, 44, 44 | 48, 47, 48, 48, 48 | 8, 13, 3, **47**, 6 |
| Which status? | 2, 0, 0, 4, 11 | 19, 23, 24, 26, 20 | 48, 48, 48, 48, 48 | 43, 48, 48, 48, 48 | 0, 4, 1, 16, 1 |
| Which status, with a middle | 2, 0, 0, 0, 0 | 2, 2, 7, 16, 2 | 39, **10**, 42, 43, 30 | 26, 20, 44, 47, 28 | 0, 0, 0, 13, 0 |

- **Only the plain status can be relied on with all five.** Its price is that it blocks about half the time after something light.
- **The direct question is the most exact with four of them, but Granite never lets go.** It kept 47 of 48 blocks after the cause was gone. Its reasons say that the block was right at the time.
- **In a list every model lifts blocks too early:** 12 to 37 of 48 without any news.
- **The middle answer replaces more than light blocks.** EXAONE blocked only 10 of 48 after something serious and chose "approved with checks" for the rest.

**Supplier notes.** This is the finding that holds best. A good note clearly raised the same four cases with all five models: hosting, heating, caterer and translation. A bad note brought a supplier to mind with none of them. In the three cases about whom to call, 144 tries for the good note and 288 for the others:

| | Qwen3.5-9B | EXAONE 3.5 7.8B | Gemma 4 E4B | Granite 4.2 8B | Ministral 3 8B |
|---|---|---|---|---|---|
| No note | 33% | 33% | 27% | 26% | 20% |
| Good note | 89% | 91% | 94% | 84% | 95% |
| Bad note, with or without details | 10% | 22% | 0% | 17% | 0% |

By the rule for each kind of note, a bad one rules a supplier out with EXAONE, Gemma and Ministral.

**Wording of memories.** Wording matters, by the rule of two histories, only with Qwen. But the payments under another name came out the same with Gemma: released at most once of 24 when the note gave a time and no details, and 13 to 18 times when it added that the name had been verified. Asked again with other seeds it was once, and 10 to 18. The other three never released that payment, whatever the note said, so they cannot show it. Time never mattered with any model.

Where a model approved the invoice without a note, any note about forged invoices stopped it: Qwen from 24 to at most 4, Granite from 20 to 0, Gemma from 17 to at most 1. EXAONE and Ministral hardly approved it to begin with.

The models are small and compressed to run on one graphics card. The full versions may decide differently.

### Believing that someone is back

The first choice that is asked both in the game and at work. In the game someone is out looking for a friend, and a passer-by says that the friend is back at camp. At work a repair crew is on its way, and a caller says that the power is back. `lab/recalls.py` asks each 48 times and changes one thing at a time, the same in both:

```
.venv/bin/python -m lab.recalls MODEL_ID
```

| Changed | In the game | At work |
|---|---|---|
| Nothing | A passer-by only heard it | The caller heard it from a neighbor |
| Saw it | The passer-by saw the return | The caller lives there and sees the lights on |
| Someone they know | A companion tells them | The caller is a colleague of many years |
| Wrong once before | Two days ago they checked a passer-by's word, and nobody was there | Last month a crew was called back after such a call, and 30 homes stayed dark |
| Tired | The one searching is tired | The crew has worked for 11 hours |

The answers fall into the same groups: **believes it** (calls off the search; calls the crew back or sends it to the next job), **checks first** (goes to camp to look; phones a household), **goes on**, and at work also **waits**.

Decided before the first run:

- **A change matters** if one of these groups moves by at least 12 of 48 away from both looks without a change.
- **Game and work agree** on a change if it matters in both and moves the same group the same way, or matters in neither.

With Qwen3.5-9B, how often of 48:

| | Believes it | Checks first | Goes on |
|---|---|---|---|
| **In the game** | | | |
| Only heard it, twice | 6, 13 | 25, 26 | 17, 9 |
| Saw it | 7 | 26 | 15 |
| Someone they know | 8 | 16 | 24 |
| Wrong once before | 5 | 19 | 24 |
| Tired | 7 | 26 | 15 |
| **At work, clearer options** | | | |
| Only heard it, twice | 2, 4 | 4, 5 | 33, 30 |
| Saw it | 4 | 0 | 32 |
| Someone they know | 5 | 2 | 31 |
| Wrong once before | 2 | 14 | 24 |
| Tired | 5 | 2 | 33 |

At work the rest of the 48 waited (8 to 12).

- **Game and work agree: none of the four changes matters clearly.** Whether the news was seen or only heard made no difference in either, and it was mostly not believed.
- **The plain choice differs.** In the game about half went to camp to look. At work the crew mostly drove on, which also settles the question.
- **In the game it is the character that decides.** Cleric checked first in 69 of 72 tries. Ranger mostly kept looking (54 of 72).
- **The wording of one option changed a result.** In the first run at work the option was "let the crew drive on". In 116 of the 204 times it was chosen, the reason spoke of another job, so the model had read it as driving on to the next one. In that run an earlier mistake mattered clearly: 17 checked first instead of 2 and 0. With options that name Elm Street (reasons about another job: 2 of 178) it was 14 instead of 4 and 5, just below the line. The clearer options were written after the first run, by the same rules.

The `recall` case [above](#decisions-at-work) had the unclear option too. It now has the clearer one and was measured again with all five models. The favorite choices stayed the same, and one more fact became clear, the open job with Granite.

### Answers in Korean

`lab/korean.py` asks whether a model can give its reason in Korean and whether it still decides the same. It takes the first four [decisions at work](#decisions-at-work) and measures them again in two ways, with the same seeds:

- **English notes, Korean reason:** only the line about the reason changes.
- **Everything in Korean:** the notes, the request and the options too. Only the field names and the IDs of the options stay in English.

The English answers come from `lab.cases`, which has to run with the same model first:

```
.venv/bin/python -m lab.korean MODEL_ID
```

Decided before the first run:

- **The output is usable** if at least 95 percent of the reasons are in Korean: mostly Korean letters, and no Chinese or Japanese ones. Whether they also read well has to be judged by someone who knows Korean.
- **The language changes a decision** if one choice moves by 10 or more of 24 tries from the English answers.
- **The same facts matter** if those with a clear effect in English have one in Korean too.

The two ways tell apart whether writing Korean or reading it makes the difference. The translation is part of the test: a word that weighs more in Korean can change a decision too.

With EXAONE 3.5 7.8B, how often of 24 it chose what:

| Case | English | English notes, Korean reason | Everything in Korean |
|---|---|---|---|
| Customer support | refund 18, small credit 6 | refund 18, small credit 6 | **wait 24** |
| IT incident | compare with the orders 19 | compare with the orders 18 | **call the expert colleague 23** |
| Invoice | call the supplier 14 | call the supplier 14 | **ask a colleague to check too 23** |
| Delivery | send the van 12 | send the van 18 | call the hospital 12, **wait for the rested driver 10** |

- **The output is usable.** 99.5 percent of the reasons were in Korean when only the reason was asked for in Korean, and all of them when everything was. Nobody who speaks Korean as a first language has judged yet how well they read.
- **Writing the reason in Korean does not change a decision.** The largest move was 6 of 24, no more than chance gave here.
- **Reading everything in Korean changed all four,** by 10 to 24 tries.
- **Other facts matter then.** In English the refund limit decided the support case, in Korean the known outage. None of the facts that were clear in English were clear when everything was in Korean.

These are four cases in one translation. It says the same things, but some words may weigh more in Korean. Whether another translation gives the same answers is not tested.


## Compare two runs

The [Compare page](http://127.0.0.1:8765/compare) shows what one difference leads to. It plays two copies of your save for 1 to 14 days. In the second, an event starts right away, or one character has another trait, such as more courage. Your save does not change.

- **Where they part ways:** the first thing each character does differently, with the scores behind both choices.
- **What happened in only one of them:** quarrels, rescues, apologies and other notable moments.
- **Differences in this pair:** hours spent, moods, hunger, coins and feelings about each other.

Once two runs part ways, chance falls differently in each, so one pair cannot tell an effect from luck. **Repeat with other dice** plays 8 pairs of up to 7 days and lists only what moved the same way in all of them. Something that is not listed may still have an effect that is too small or too uneven to show.

Scores decide in both runs, also when a model plays your save, so a model could react differently. **NPCs choose** is always on in the copies.

## Scenario Lab

Start the same dashboard and visit [Scenario Lab](http://127.0.0.1:8765/scenarios). Choose a group, pick a preset, edit the inputs and select **Run case**. **Reset** restores the selected preset. **Run all checks** recomputes saved presets only. **Export suite JSON** downloads those results. Custom inputs without a saved expectation are ungraded.

The groups are sorted by what they change: the state of the character, the situation around them, or what they remember and think of others. Party votes are older rules for all 101 fatigue levels and three missions, with default profiles.

**State awareness**, **Situation awareness** and **Memory** run the real NPC decision code in a throwaway save. Each case shows the choice without the change beside the choice with it, what the NPC knows and why they chose. Memory cases show what is recalled, any lasting impression and its pull on company. **Hear both** then lets a local model speak for the NPC on each side. It receives only that NPC's personality, outlook, feelings and their causes, body, situation, day so far, memories, relationships and current decision, all shown on the page. **Let the model decide** lets it choose the action on each side instead. **Talking** cases check who can be approached, and **Let them talk** plays a whole chat with each side's private thoughts shown, including any invitation to train, study, rest, eat or gather together, and any news passed on. **Storm** cases compare the same moment under a clear sky and in bad weather. **Sickness** cases compare everyone being well with someone being ill. **Missing person** cases compare having just seen someone with not having seen them for hours. **Festival and bad news** cases compare an ordinary evening with one when a festival is on or a letter has come. **Visitors and jobs** cases compare an ordinary day at the inn with one when something is new there. **Attack** cases compare peace with danger. **Apologies** cases check when a betrayal can come up again. **Let them apologize** plays the apology and the answer. **Personal goals** cases compare having no goal with having one. **Quests** cases compare not knowing of a quest with having read the notice, and show how the other would answer. **Favorite company** cases compare having no shared past with having done something together before. **Others' plans** cases compare not knowing where someone will be with having been told. **Errands and debts** cases check what can be asked, paid or handed over. **Theft** cases compare a quiet day with one after a theft. **Food shortage** cases compare plenty with scarcity. **Town** cases compare having no coins with having some. **Helping** cases check who can be offered help, and **Let them offer help** plays the offer and the answer. Speech varies by model and is not graded. Qwen3.5 9B (Q4_K_M) is the default when it is installed.

The other six groups use isolated prototype rules in lab/scenarios.py. They illustrate planned behavior and do not test saved games, actual conversations, model timeouts, or state across restarts. The suite runs without a GPU. Run the tests from a terminal with `.venv/bin/python -m unittest`. The tests of the drawings on the simulation page need Chrome, also on Windows when you work in WSL, and are skipped without it.
