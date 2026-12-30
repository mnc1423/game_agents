# Plans

[Back to the README](../README.md) · [Task list](../TODO.md#action-plan)

What to build next, in order. Numbers are starting points to tune. Steps marked **Built** are done; the [guide](guide.md#simulation) describes how they work now.

**Situations** happen to the NPCs, like the storm and sickness. Each changes what they know, feel and can choose.

| Step | What it adds | Builds on |
|---|---|---|
| [10. Someone goes missing](#10-someone-goes-missing) · **Built** | Worry, searching together, rescue | Sightings, looking for people, storms, wounds |
| [11. Food shortage](#11-food-shortage) · **Built** | Sharing or keeping when there is not enough | Camp stores, market, coins |
| [12. Theft and suspicion](#12-theft-and-suspicion) · **Built** | Wrong beliefs, accusations | Private knowledge, news |
| [13. Attack on the camp](#13-attack-on-the-camp) · **Built** | Danger, courage, protecting others | Storm warnings, wounds, bandages |
| [14. Visitors and paid jobs](#14-visitors-and-paid-jobs) · **Built** | A stranger, group work | Market, promises, coins |
| [15. Festival and bad news](#15-festival-and-bad-news) · **Built** | Shared joy and grief | Town, feelings |

**Other work** improves how the NPCs behave in every situation.

| Step | What it adds | Builds on |
|---|---|---|
| [16. Better decisions and chats](#16-better-decisions-and-chats) · **Built** | Reasons that match choices, chats that end | Saved runs, chat prompts |
| [17. Apologies and making up](#17-apologies-and-making-up) · **Built** | A way back after conflict | Resentment, grievances, theft |
| [18. Personal goals](#18-personal-goals) · **Built** | Plans that last for days | Ambitions, activities, coins |
| [19. Errands and debts](#19-errands-and-debts) · **Built** | Asking favors, paying back | Market, promises |
| [20. Keeping away](#20-keeping-away) · **Built** | A lasting wish for distance after a hurt | Grievances, apologies, sightings |
| [21. Others' plans](#21-others-plans) · **Built** | Knowing where someone means to be later | Chats, news, keeping away |
| [22. Favorite company](#22-favorite-company) · **Built** | Liking an activity more with one person than another | Doing things together, invitations |
| [23. Quests](#23-quests) · **Built** | Forming a party, terms, danger and pay | Notices, chats, keeping away |

## Rules for every step

- The model chooses. Code offers what is possible, checks the choice and applies the result. Scores only choose without a model.
- Prompts state facts, never advice.
- NPCs know only what they did, saw or were told. They can be wrong.
- Every situation has a button on the Simulation page. **Random events** may also start it, but never while another serious one is under way.
- The same save always gives the same result, in small steps or after a restart. With no event, results stay as they are now.
- Each step ends with tests, Scenario Lab cases comparing the same moment with and without the change, a 30-day run without a model, a check with the local model, and an updated guide.

## 10. Someone goes missing

**Built.**

**How it starts.** The **Someone goes missing** button, or 1 day in 12 with **Random events** on.

**What happens.** An NPC sets out for the forest and does not come back. They are lost or hurt, too weak to walk home, and get hungrier and colder while they wait.

**Who knows.** Only the missing NPC knows. The others notice an absence. Each remembers when they last saw them and where they said they were going. After about 8 waking hours without a sighting, this becomes “You have not seen Knight since yesterday morning.” Anyone can pass on a sighting.

**Choices**
- Ask others when they last saw them.
- Search one place for 90 minutes, alone or together. The forest has three parts, so one trip may find nothing.
- Carry on as usual. Someone who resents them may not care.
- The missing NPC can wait, call out or try to walk home, which may fail.

**How it ends.** A searcher in the right part finds them and helps them back, where they need care. The rescue is remembered like any other. If nobody comes, they struggle home after two days, badly hurt, and remember that nobody came. Nobody dies.

**Together with storms.** The forest stays closed during a storm, so searchers must wait or go before it breaks.

**Without a model.** The urge to search grows with friendship, compassion and hours missing, and shrinks with tiredness.

**Done when** nobody searches before they could have noticed, searchers go where they believe the person is, and the missing NPC always gets home.

## 11. Food shortage

**Built.**

**How it starts.** The **Start a food shortage** button, or 1 day in 12 with **Random events** on.

**What happens.** Part of the camp stores spoils. For three days the forest yields one portion a trip instead of three, and the market has half its usual food at double the price.

**Who knows.** Spoiled food is seen at camp. A poor harvest is learned by gathering, and prices by visiting town. All of it can be told.

**Choices.** Eat now or leave it for someone hungrier. Give someone a portion. Buy for everyone or eat alone at the inn. Agree on a fair share in a chat.

**How it ends.** Harvest and prices return to normal after three days. Hunger drains energy and mood as it does now, but never kills.

**Without a model.** Compassion and duty favor leaving food for others. Hunger and resentment work against it.

**Done when** the generous and the selfish act differently, others remember who did what, and nobody is stuck at full hunger.

## 12. Theft and suspicion

**Built.**

**How it starts.** The **Steal something** button, or 1 day in 14 with **Random events** on.

**What happens.** Food or coins disappear while nobody is watching. The thief is an outsider by default. A setting allows an NPC in serious need to take something.

**Who knows.** Only a witness knows who did it. The others notice what is missing when they next look, and know who they have seen near the camp.

**Choices.** Ask around, share a suspicion, accuse someone, keep watch, or say nothing. The accused can deny it, admit it or give it back.

**New rule.** A suspicion is stored as a belief, separate from facts and marked as uncertain. Hearing “I think it was Ranger” never becomes “it was Ranger”.

**How it ends.** The truth comes out through a witness or a confession, or the matter fades. A false accusation is remembered by the person accused.

**Done when** NPCs can be wrong for good reasons, change their minds on new evidence, and never know the culprit without a source.

## 13. Attack on the camp

**Built.**

**How it starts.** The **Attack the camp** button, or 1 day in 20 with **Random events** on.

**What happens.** Wolves or bandits approach. There are tracks in the forest first, then the attack at camp some hours later.

**Who knows.** Only those who were in the forest see the tracks, and they can warn the others.

**Choices.** Before: warn people, stay at the inn, prepare defenses or carry on. During: defend, protect a chosen person, hide or flee.

**How it ends.** The number of defenders, their combat skill and any preparation decide the result, with a little luck from the save's seed. NPCs may be hurt and food may be lost. Nobody dies. Protecting someone and running away are both remembered.

**Without a model.** Courage, combat and friendship favor staying. Fear, wounds and tiredness favor leaving.

**Done when** a warned camp does better than a surprised one, and bravery and fear both show up in the same party.

## 14. Visitors and paid jobs

**Built.** The traveler tells stories and sells a trinket, but does not ask for help. The pay is always split evenly.

**How it starts.** The **Send a visitor** and **Post a job** buttons, or 1 day in 8 with **Random events** on.

**Visitor.** A traveler stays at the inn for two days. They follow a small script and need no model. They bring news, sell one rare item or ask for help. NPCs who meet them can tell the others.

**Paid job.** A notice at the inn offers 40 coins for a job that needs two people for half a day. Only those who visit the inn see it. They must find a partner, agree on the split and both turn up.

**Done when** word about the visitor or the job spreads only by being told, and someone who does not turn up is remembered for it.

## 15. Festival and bad news

**Built.** The festival opens one or two days after it is announced, always at 18:00.

**How it starts.** The **Announce a festival** and **Send bad news** buttons, or 1 day in 15 with **Random events** on.

**Festival.** The town announces an evening festival two days ahead. NPCs can go, invite someone, or stay away. Going together lifts mood and friendship. Being left out can hurt.

**Bad news.** A letter reaches one NPC about someone at home. They grieve for several days. Only they know why, unless they tell someone. Others see a low mood and can ask or keep them company.

**Done when** the same festival brings some closer and leaves others lonely, and nobody mentions the letter without having been told.

## 16. Better decisions and chats

**Built.** Measured with Qwen3.5 9B on eight 12-hour saves: a quiet day and seven with events.

| | Before | After |
| --- | --- | --- |
| Reasons that do not fit, same 200 moments | 10 | 3 |
| Chats at six lines, same 42 chats | 43% | 7% |
| Chats at six lines, new saves | 16 of 42 (38%) | 5 of 45 (11%) |

- **Kept for decisions:** the choice before the reason. Shorter option texts did not help (11 did not fit) and a second look helped little (8).
- **Kept for chats:** the line count, a refusal that also ends the talk, and ending when a plan is put off until later. The reason still comes first here, because the other order made chats longer.
- **Added afterwards:** characters can ask what someone knows about a theft, and remember the answer. A line someone has already said word for word is asked for once more. A new game begins at 06:00, because starting rested at midnight left everyone awake for about 20 hours on the first day.
- **Still open:** new saves were just above the goal of one chat in ten, and four of the five long ones were about the theft. Replaying ten theft chats with six seeds each gave 25 of 60 at six lines before asking was added and 19 of 60 after, which may be chance. Most long ones move on to something new, such as keeping watch. Nobody repeated their own line in the last 60, against 3 before.

The original plan follows.

**The problem.** Some reasons do not fit the choice, such as “I'll grab a bite” followed by resting. About a third of chats run to the six-line limit.

**Reasons**
1. Collect about 200 real decisions from saved runs and mark the ones that do not fit. This gives a score to beat.
2. Try three changes separately on the same decisions: choice before reason, shorter option texts, and a second look only when the reason names a different listed action.
3. Keep whichever lowers the mismatches most without slowing decisions by more than a quarter.

**Chats**
1. Show each speaker how many lines have been spoken and what has already been agreed.
2. End the chat when a plan is made or both have said they are leaving.
3. Compare lengths and repeated points before and after.

**Campfire page.** Use the same speech there as in the simulation, so all four characters can talk.

**Done when** mismatches are at least halved and fewer than one chat in ten reaches the limit.

## 17. Apologies and making up

**Built.** Checked with Qwen3.5 9B, one model call per decision:

- **Apologizing:** alone with someone they had wronged, characters chose to apologize 25 times in 64. The Cleric did so most (11) and the Ranger least (2). A betrayal was the hardest to bring up, 3 in 16.
- **Answers:** in 36 apologies, 19 were accepted, 15 refused and 2 got “give me time”. Very forgiving characters refused 1 of 12, unforgiving ones 8 of 12.
- **Still open:** some apologies for a betrayal sound proud rather than sorry. Without a model, six 30-day runs had no incident that needed an apology.

**What it adds.** Someone who caused a grievance can apologize in a chat. The other can accept, ask for time or refuse. They can also make amends by returning something, helping or keeping a promise.

**Rules**
- Each grievance accepts one apology, as it does now. Repeating it changes nothing.
- Accepting lowers resentment. It does not erase the memory or restore full trust.
- Someone who asked for time is left alone for a day before the subject can come up again.

**Without a model.** Forgivingness, the size of the hurt and time since decide the answer. Pride makes apologizing harder.

**Done when** a resentful pair can become civil over several days, some pairs never do, and nobody apologizes in a loop.

## 18. Personal goals

**Built.** The [guide](guide.md#simulation) lists all eight goals.

- **Without a model:** in six 30-day runs, 132 goals were reached and 18 given up. Most take one to five days.
- **With Qwen3.5 9B:** with only the last step left, the Wizard and the Knight took it 7 times in 8. Asked what to work toward, characters picked a goal 28 times in 32.
- **Changed from the plan:** only 4 hours of practice and one new part of the forest count each day. Otherwise most goals were over in a day.
- **Still open:** with no food at camp and a hungry character, the model sometimes still trains, studies or explores. It did the same without a goal.

The original plan follows.

**What it adds.** Each NPC has one goal at a time, taken from their ambition. It has a reason, progress and a way to finish.

| Example | Progress | Finished by |
|---|---|---|
| Wizard: master a difficult spell | Hours studied | 12 hours, then a test that can fail |
| Knight: beat their own best | Hours trained | 12 hours, then a trial |
| Cleric: be ready for any illness | Medicine and bandages held | Two of each |
| Ranger: know every trail | Places explored | All parts of the forest |

**Choices.** Work on it, set it aside for something urgent, return to it, ask for help or give it up. The model picks the next goal from a few that fit.

**Prompt.** One line, such as “Your goal: master a difficult spell. 7 of 12 hours done.”

**Done when** goals survive interruptions and restarts, most finish within a week, and a crisis comes first without erasing them.

## 19. Errands and debts

**Built.** The [guide](guide.md#simulation) lists the rules.

- **Without a model:** in six 30-day runs, 9 errands were done and 5 loans made. Every debt was paid.
- **With Qwen3.5 9B, 16 tries each:** someone carrying medicine they had promised handed it over 11 times. Someone owed coins past the due date asked for them 9 times. Someone in debt with enough coins paid 6 times.
- **Answers, 8 chats each:** 1 errand, 4 loans and 4 requests for more time were accepted. Asked to pay an overdue debt, 2 paid at once, 5 promised to pay within a day and 1 refused.
- **Added to the plan:** coins can also be given to keep. An unpaid debt can be apologized for.
- **Facts added after that test:** in it, the model never chose to ask for medicine when ill or for a loan when broke. The notes now say how long an illness will last, what medicine does, that they have none, what they cannot pay for, and when they are too sick or tired to earn coins.
- **Effect of the facts, same moments before and after:** sick characters asked for some kind of help, directly or in a chat, 28 times in 72 instead of 11. Broke characters did not ask more: 5 times in 48 instead of 7.
- **Still open:** broke characters rarely ask for a loan, and the Wizard rarely asks for anything.

The original plan follows.

**What it adds.** An NPC can ask someone going to town to buy something for them, and lend, give or repay coins.

**Rules**
- A debt is a promise between two people, with an amount and a day. Only those two know about it unless they tell someone.
- The buyer pays at the market. The other pays when they next meet.
- Someone who cannot pay can ask for more time. A forgotten debt lowers trust.

**Useful for.** A very sick NPC who cannot walk to town can send a friend for medicine.

**Done when** a sick NPC can get medicine through someone else, and debts are paid, forgiven or resented, never lost.

## 20. Keeping away

**Built, not yet checked with a local model.** The [guide](guide.md#simulation) lists the rules.

**What it adds.** Someone who was hurt can decide to keep away from the person who did it, tell them so, and later decide that it is over. The wish is saved apart from the memory and the feelings, so an apology or a good mood does not end it.

- **Without a model:** in six 30-day runs with 28 slaps in all, there were 34 requests for space and 20 accepted apologies. With no hurt, results stay exactly as they were. After a hurt, two characters walk out on each other about three times as often as before, and idle and eat about as much.
- **Changed after the first runs:** characters asked for space almost every day, up to 47 times in 30 days, and nobody got to apologize. Asking again now needs a refusal or someone coming over anyway, at most three times for one hurt.
- **Left out:** quarrels never start on their own. They need the button, also with **Random events** on.
- **Still open:** whether the model uses these choices, and whether it avoids places for the right reason.

## 21. Others' plans

**Built, not yet checked with a local model.** The [guide](guide.md#simulation) lists the rules.

**What it adds.** Each character can plan one thing for later in the day. The plan is private until they tell someone, and then it travels like other news. Someone who hears that a person they keep away from will be at the library can go elsewhere, or put off an invitation there, before that person arrives.

- **Without a model:** in a 30-day run, characters made 124 plans, carried out 95 and were told of others' plans 152 times. In six more 30-day runs, each result was the same after a restart. Hunger and idle time stayed in the same range as before.
- **Left out:** plans for tomorrow, and planning something together.
- **Still open:** whether the model makes plans, mentions them and uses what it hears.

## 22. Favorite company

**Built, not yet checked with a local model.** The [guide](guide.md#simulation) lists the rules.

**What it adds.** Characters come to like an activity more with one person than another, from how it went. It is kept apart from friendship and trust, by character, companion and activity.

- **Without a model:** in six 30-day runs, Knight and Ranger usually came to favor each other for training, and Wizard and Cleric sometimes for studying. Characters did about as much together as before, and hunger and idle time stayed in the same range. Six runs with quarrels gave the same result after a restart.
- **Left out:** picking companions for a dangerous trip, where protection matters more than fun. That belongs to party invitations.
- **Still open:** whether the model uses it when it invites someone or answers.

## 23. Quests

**Built, not yet checked with a local model.** The [guide](guide.md#simulation) lists the rules.

**What it adds.** Characters form a party themselves: someone reads a notice, asks others, bargains, and leaves with whoever still wants to go in the morning.

- **Without a model:** in six 30-day runs with a quest about every five days, 42 were posted and 34 parties went, mostly two people. 19 succeeded and 15 failed. Someone asked for more pay 4 times. Results were the same after a restart, and runs without events stayed exactly as they were.
- **Hardly seen without a model:** backing out in the morning, and refusing to go with someone. Both are tested separately.
- **Left out:** the player as a party member, roles such as a protector, and other choices during the quest.
- **Still open:** whether the model invites the right people, bargains, and gives reasons that fit.

## After these

**A week with the local model: done.** Four saves ran for seven days with Qwen3.5 9B. Two had only random events, and two also had one event started each day.

- **Steady:** 2,515 model calls without an error. The largest prompt was 1,603 tokens, and the app allows 2,048.
- **Chats:** 4 of 739 lines nearly repeated one of the speaker's last 20.
- **Friendships:** they went different ways. Most stayed near 50, the closest pair reached 79 and the coldest fell to 45. Resentment was 0 between everyone at the end.
- **Asking:** characters chose to ask for an errand or a loan 15 times, 13 of them the Cleric for supplies. One request was accepted, an errand that was then forgotten.
- **Hunger:** in every save one character reached 100 at some point, mostly by going to sleep hungry.

**Refusals and hunger: improved.** Both came mostly from facts the notes left out.

- **Hunger:** characters believed that resting helps against it. The notes now say that only eating does, and that hunger grows during rest and sleep.
- **Requests:** the one asked only heard the spoken words. They are now told what is asked, by when, what a trip takes, what it costs them, and whether the other is too sick to walk.

The same moments with Qwen, before and after:

| Moment | Before | After |
|---|---|---|
| Hungry (50 or more) with a meal in reach: ate, or asked for food | 8 of 41 | 18 of 41 |
| Asked for medicine by someone ill: agreed | 14 of 24 | 19 of 24 |
| Asked for medicine for a goal: agreed | 11 of 24 | 18 of 24 |
| Asked for a loan: lent or gave | 6 of 24 | 8 of 24 |

**Still open**
- Loans are mostly refused, and the Knight refused all 6 requests.
- Whether errands get done over several days with the model has not been tested again.
