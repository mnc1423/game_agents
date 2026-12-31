# Autonomous RPG party members

**First milestone** — A player invites three coworkers on a mission. One volunteers despite being tired. An elf who noticed the fatigue can refuse on that coworker's behalf. The player can ask why, change the roster, or let the coworker rest and try again.

Backend only. Start with party invitations and negotiation. Then test whether characters initiate interactions during downtime. Defer combat, graphics, voice and fine-tuning.

## What is left

Checked against the code on 2026-12-31. Details are in the sections below.

- **Start here:** the list under [Next session](#next-session).
- **Needs the GPU:** keeping away, others' plans, favorite company and quests, all with Qwen.
- **Player's part:** helping two characters make up through private chats.
- **Characters:** a list of needs with priorities.
- **Campfire page:** all four characters talking the way they do in the simulation.
- **Party invitations from the player:** characters form parties for quests themselves, with pay, danger and terms. You cannot invite them or join yet.

## Today, 2026-12-31

Details are under [Next session](#next-session).

1. [x] **Paint the camp** — Done with Nano Banana over our own 3D layout, without Blender. See [Continue on another computer](#continue-on-another-computer).
2. [x] **Eight directions for the Cleric** — Made with Nano Banana in the browser and put together by `art/turns.py`. Mage and Ranger follow. For them, order one picture with the front, side, angled back and back view first, and use each view as the reference for its direction. With only the angled front view, the front came out turned to the side twice.
   - [ ] **Mage and Ranger in eight directions** — Four-sided pictures are done for both, and the Mage’s S and SE. Missing: Mage E, NE, N and Ranger S, SE, E, NE, N. Prompts and references are in `art/nb3/wizard` and `art/nb3/ranger`, which are not in the repository. Gemini’s free limit is about 12 pictures at a time.
   - [ ] **Other movements** — Sitting seen from behind, fighting, casting, shooting and lying down, for all four.
3. [x] **Fix what went wrong in the Qwen run** — Medicine for hunger, lost while very hungry, very hungry but busy, and going on patrol sick. Errands need a longer run.
4. [x] **Finish the camp** — Festival look and live motion. The whole-town view is no longer shown.
   - [x] **Strolling and talking** — Idle characters stroll, and those who talk or help walk up to and face each other. Checked with half a day of Qwen decisions.
   - [ ] **Shadows on furniture** — The shadow of someone behind a table falls on top of it.
5. [ ] **Tidy the code** — Split `chat`, test the camp page, shorten this list.

## Feelings that beat good sense

People do things that make no sense when a feeling is strong. The rule for all of these: code makes the feeling real and leaves the pointless choice open with its plain facts. The model decides. It is never told to act irrationally.

| Feeling or past | What they might do | What is missing |
|---|---|---|
| Fear after a bad wound | Drink potions at full health | Built. With Qwen, Wizard did it in 7 of 16 tries and Knight in none |
| Fear after a bad wound | Hide behind a friend, as in the reference video | Built. With Qwen, Wizard did it in 13 of 16 tries after an attack |
| Fear after a bad wound | Hide although the attack is over, or refuse to sleep alone | Hiding in peace, sleeping near someone |
| Fear of a place | Stay out of the forest where they got lost, even when hungry | Fear tied to a place |
| Having starved | Eat when full, or hide food from the others | Eating when not hungry, a private store |
| Having been robbed | Count their coins again and again, or accuse someone without proof | Checking belongings, accusing on a feeling |
| Grief | Stay in bed, forget to eat, or work without a break | Grief that dulls hunger, or work while exhausted |
| Anger | Start a quarrel, or train until they get hurt | Training while in pain |
| Wounded pride | Try again at once after failing, or refuse help while badly hurt | Trying again while tired or hurt |
| Shame | Avoid the friend they let down instead of saying sorry | Keeping away out of shame |
| Guilt | Give away coins they need themselves | Small gifts of coins after hurting someone |
| Jealousy | Turn down a friend who spent the day with someone else | Seeing it as a slight |
| Loneliness | Agree to something dangerous only for the company | Nothing, only needs testing |
| Gratitude | Follow the one who saved them, even into danger | Nothing, only needs testing |
| Joy | Spend all their coins at the festival | Things to buy there |

## Continue on another computer

Written on 2026-12-31.

**What git does not carry:** your save `campfire.sqlite3`, the model files, `backups`, the Qwen runs in `.runtime`, and Claude's memory and skills. Copy the save if you want to go on with the same game.

**How we work**

- One simple commit for each finished step, not one for each file. The user pushes. Claude never does.
- Work happens on the branch `npc-actions` and goes into `main` after the user says yes.
- Before a commit, run all tests: `python3 -m unittest discover tests`.

**Painting a place**

1. `pip install pillow numpy`, then `python3 art/iso/paint.py setup FOLDER`. The folder must be reachable for a Claude session that can use the browser. On Windows with WSL that is a folder under `/mnt/c`. Places that are already painted are left out.
2. In that folder, tell the browser session: *Read CLAUDE.md, then start the scene `inn` and do the jobs until it is finished.* It asks Nano Banana for one tile after another. `next.py` checks each one and writes the next job.
3. `python3 art/iso/paint.py finish FOLDER inn`, then `python3 art/iso/places.py inn`. This makes the day and night pictures.
4. Look at them on the simulation page, run the tests and commit.

Do not change the layout of a place in `art/iso` while it is being painted or afterwards. The painting has to fit it dot for dot.

The painting method comes from the skill set [nb3-pixel-craft](https://github.com/cayden970207/nb3-pixel-craft). The steps above do not need it installed. Characters with eight directions do.

## Next session

Written on 2026-12-31. The findings come from the three-day Qwen run (four saves in `.runtime/qwen-three-days`) and a look through the code.

**Background and drawings**

- [x] **Paint the camp** — 11 tiles, day and night, in the game.
- [ ] **Paint the other places** — Tavern (`inn`, 11 tiles), guest room (6), market (10), library, training ground and forest (11 each). Start with the tavern, to see how a room turns out.
- [ ] **Close-up views still missing** — Deep forest, river, waterfall, old quarry, old mine, ruins and old road.
- [ ] **Bring the other heroes to the Knight's size** — They are 41 to 46 dots tall, he is 51. The eight-direction pictures will fix this.
- [x] **Whole town** — Taken off the page. Only the close-up places are shown.
- [ ] **Remove the code of the whole-town view** — `paintTown` and what only it uses in `pages/town.js`, `pages/backdrop.js` and `pages/effects.js`.
- [x] **Watch the camp move** — The walking speed fits the steps of the Knight and the Cleric. One bandit stood inside a bush and was moved.
- [x] **Festival look in the camp** — Lanterns by day and night, fireworks behind the trees at night, neither in a storm.
- [ ] **Put the script for `knight-turns.png` into `art`** — `art/turns.py` makes the Cleric’s. The Knight’s script is still outside the project, so his picture cannot be made again from here.

**Behavior to fix**

- [x] **Medicine is not food** — The options now say that medicine only helps against illness, and a loan names the price of a meal. Qwen named medicine for hunger in 3 of 12 tries before and in none of 12 after.
- [x] **Lost while very hungry** — Someone lost can look for berries and roots. A hungry Knight did so in 9 of 12 tries.
- [x] **Very hungry but doing something else** — Hunger had no effect on training, so ignoring it was reasonable. Practice now counts half while very hungry, and the notes say so. A very hungry Knight trained in 11 of 12 tries before and ate in 12 of 12 after.
- [ ] **Errands hardly happen** — They could be asked for in 32 of 713 decisions and were chosen in none. They now also cover healing potions, and the option says when someone cannot go to town. Check in the next long Qwen run whether that is enough.
- [x] **Going on a quest while ill** — Illness now lowers the chance of success, and they are told. With and without the change, a sick Cleric stayed home in 12 of 12 tries once the moment to leave came, so this does not explain the two sick patrols. Look at them again in the next long Qwen run.

**Code to tidy**

- [ ] **Split `chat` in `simulation/talking.py`** — One function of about 255 lines. Separate offering, answering and applying.
- [ ] **Shorten `do_POST` in `dashboard.py`** — About 105 lines. One small function for each address, as a table.
- [ ] **Unused imports** — Start with `characters/prompts.py`, `lab/awareness.py` and `simulation/quests.py`. Some names are imported for other files, so run the tests after each.
- [ ] **Test the camp page** — The tests only check that `stage.js` is served. Test at least which way someone faces and that whoever leaves disappears.
- [ ] **Shorten this list** — The older sections on player invitations repeat things that are built or were dropped.

## Next: talking and helping

The model decides, as it does for activities. Code offers what is possible, checks the choice and applies the results.

1. **Talking**
   - [x] Offer "talk to X" for each person at the same place. The model picks whom to approach and what to say.
   - [x] Let the other NPC's model accept, decline or end the chat from its own private notes.
   - [x] Remember chats and refusals. Do not offer the same person again soon after a no.
   - [x] Let chats change friendship slowly in either direction. Cap lines per chat and chats per day.
   - [x] Let NPCs pass on what they know, so news spreads only by being told.
   - [x] Recall what is linked to the person they are with first. Keep promises to do something later until they are done or two days old.
   - [x] Show each NPC's knowledge graph on a page.
   - [x] Let a chat lead to training, studying or resting together. Either side may invite, and the other accepts or refuses.
   - [x] Help chats end naturally. About a third run to the 6-line limit. About one in ten does now.
2. **Helping**
   - [x] Show visible tiredness and injury to people at the same place only.
   - [x] Offer "help X". The other NPC may refuse, and both remember it.
   - [x] Let a hurt or tired NPC ask for help. The other may refuse.
   - [x] Tidy up how promises are kept. NPCs can go and keep one, look for the other person, or let it go.
   - [x] Let an NPC go looking for someone they saw in need, where they believe that person is.
3. **Checks**
   - [x] Add Scenario Lab cases for both, showing each side's decision and reason.
   - [x] Run several days with the model. Nobody should chat nonstop, get stuck, or end up loving or hating everyone.
   - [x] Keep it working without a model, using scores.
4. **Improve decisions**
   - [x] Reduce reasons that do not fit the choice, such as "I wish to study, but Cleric is here" followed by waiting. Down from 10 to 3 in 200.
   - [x] Reconsider an activity when a friend arrives or something important happens, not only when a resented person does.
   - [ ] Use the new speech on the Campfire page.

What comes next is in the action plan below.

## Action plan

Each step works with and without the model. Numbers are starting points to tune.

| Action | Today | Plan |
|---|---|---|
| Study, train | Working | No change |
| Rest | Working, a one-hour break while awake | No change |
| Sleep | Working, 8 hours, mostly at night | No change |
| Talk, invite | Working, with or without a model | No change |
| Help | Working, including asking for help and cooking for the hungry | No change |
| Eat | Working, 30 minutes at camp, uses 1 food, hunger −50 | No change |
| Gather | Working, 2 hours in the forest, brings back 3 food, tiring | No change |
| Work | Working, 2 hours at the inn, earns 8 coins, tiring | No change |
| Buy a meal | Working, 4 coins at the inn, hunger −50, can pay for a hungry friend | No change |
| Shop in town | Working, 90 minutes there and back, food for camp, bandages or medicine | No change |
| Wait, leave | Working, including reconsidering after arrivals and important events | No change |

Food is shared at camp. Hunger rises about 5 points an hour awake and half that asleep. It drains energy and mood but never kills.

- [x] **Preparation** — Keep activity names in one list and give each activity its own scoring, so new ones are not scored as training.
- [x] **1. Talking and helping without a model** — Score whom to talk to, invite or help, and whether to accept. Keep the current chat limits and private knowledge.
- [x] **2. Asking for help and promises** — A hurt or tired NPC can ask, and the other may refuse. Go and keep a promise, or let it go.
- [x] **3. Hunger, eating and gathering** — Build these together, since eating needs a food supply.
- [x] **4. Sleep and a daily rhythm** — Sleepiness builds while awake. NPCs prefer to sleep at night.
- [x] **5. Reconsidering activities** — React to friends arriving, visible needs, their own body and important news. Impulses vary with personality.
- [x] **6. Work and coins** — Give NPCs a second way to eat, and something to earn and share.
   - [x] Save coins for each NPC. Old saves start everyone with the same small amount.
   - [x] Work at the inn for 2 hours to earn coins. It is tiring, and leaving early pays for the time worked.
   - [x] Buy a meal at the inn. It reduces hunger like eating at camp, but costs coins instead of camp food.
   - [x] Let an NPC pay for a hungry friend's meal. The friend may refuse, and both remember it.
   - [x] Tell the model its own coins and the prices. Nobody knows how many coins another NPC has unless told.
   - [x] Score work by need for coins, duty and tiredness, so NPCs neither work all day nor go broke.
   - [x] Show coins on the Simulation page.

- [x] **7. Events and the storm** — Things that happen to the whole camp and change everyone's plans.
   - [x] Queue world events like activities, so they survive restarts and give the same result every time.
   - [x] Clouds gather two hours before a storm. Only NPCs outdoors see them, and they can tell the others.
   - [x] The storm closes the forest and the training ground, sends people there back to camp and makes walking unpleasant.
   - [x] Let busy NPCs reconsider when clouds gather, the storm breaks and it passes.
   - [x] Start one from the Simulation page, or turn on random events. Compare decisions in the Scenario Lab.
- [x] **8. A town with a market** — A reason to earn coins, and a second way to resupply.
   - [x] Add the town as a place that takes time to walk to and back.
   - [x] Sell food for the camp stores and bandages that make treating wounds work better. Everything costs coins.
   - [x] Let NPCs carry what they buy and put food into the camp stores. Others see it only when they are there.
   - [x] Limit the market's stock and refill it each day. NPCs know something sold out only from being there or being told.
   - [x] Close the road during a storm, so buying ahead matters.
- [x] **9. Sickness** — Someone falls ill and needs rest and care.
   - [x] Illness drains energy and mood. The very sick cannot train, gather, work or walk to town.
   - [x] Sleep, rest, care and medicine shorten it. The market sells medicine.
   - [x] Others see it only in the same place, and may catch it there.
   - [x] Offer, ask for and accept care, with or without a model.

The steps below are described in [docs/plans.md](docs/plans.md).

Situations, like the storm and sickness:

- [x] **10. Someone goes missing** — The others notice, worry and decide whether to search.
- [x] **11. Food shortage** — Share, save or look after yourself when there is not enough.
- [x] **12. Theft and suspicion** — Something is stolen, and NPCs can suspect the wrong person.
- [x] **13. Attack on the camp** — Warn, defend, protect, hide or flee.
- [x] **14. Visitors and paid jobs** — A stranger at the inn, and work that needs a partner.
- [x] **15. Festival and bad news** — Shared joy and private grief.

Other work:

- [x] **16. Better decisions and chats** — Reasons that fit the choice, and chats that end naturally.
- [x] **17. Apologies and making up** — A way back after a grievance.
- [x] **18. Personal goals** — One goal at a time that lasts for days.
- [x] **19. Errands and debts** — Ask someone to buy something, and pay them back.
- [x] **20. Keeping away** — A lasting wish for distance after a hurt, separate from the memory and the feelings.
- [x] **21. Others' plans** — Knowing where someone means to be later.
   - [x] Let characters plan one thing a day for the afternoon or evening. It is private until they tell someone.
   - [x] Let others hear about it, pass it on and take it into account when they choose or are invited.
   - [x] Stop counting on a plan once its time is over or the person is seen elsewhere.
- [x] **22. Favorite company** — Liking an activity more with one person than another.
   - [x] Remember how each shared activity went, apart from friendship.
   - [x] Let it weigh in when they invite, answer or choose where to go. A wish to keep away is stronger.
- [x] **23. Quests** — Characters form a party for a quest from the inn.
   - [x] Post quests with pay and danger. Only those who read the notice or are told know of them.
   - [x] Let them invite, refuse and set terms: more pay, or without someone.
   - [x] Ask everyone again in the morning, once they know who is coming.
   - [x] Decide the outcome from the party, pay or hurt them, and let them remember it.

Checks for every step, repeated each time:

- Existing and new tests pass, and old saves still load.
- A 30-day run without a model gives the same result every time, including after a restart on day 15. Nobody gets stuck or starves.
- NPCs act only on what they know.
- After the last step, run several days with the local model.

Next:

- [x] **Why this choice?** — See what led to a decision, and test which facts mattered.
- [x] **Refused requests** — Tell the one asked what a yes would mean.
- [x] **Sleeping hungry** — Tell them that only eating eases hunger.
- [x] **Movement** — Walking between places, and simple poses for sleeping, working and more.
- [x] **Walking animations** — Moving legs and a sitting pose for each character, plus wolves, bandits and the traveler.
- [x] **Dot art and effects** — A detailed background with the quest places, plus weather, lights and small signs for what everyone does and how they are.
- [x] **New look for the heroes** — Wizard, Knight, Cleric and Ranger redrawn from new reference pictures.
- [ ] **Moves for each character** — A sword swing, a spell, a bow shot and a healing prayer for the new look.
- [x] **The camp from close up** — The camp as a small stage seen at an angle, by day, at night, in a storm and during an attack.
- [ ] **More places from close up** — Inn, library, town, training ground and forest in the same style.
- [ ] **Eight directions** — Heroes who turn to face where they walk.
   - [x] Knight
   - [ ] Wizard
   - [ ] Cleric
   - [ ] Ranger
- [x] **Three-day check with Qwen** — Four saves, three days each:
   - [x] Do characters accept and deliver errands now that they know what a request means? *Not shown. The only errand asked for was refused.*
   - [x] Do hungry characters eat or ask for food before they reach 100 hunger? *Mostly. “Hungry” usually leads to eating, but a few carried on while very hungry.*
   - [x] Are there any errors, oversized prompts or repeated lines? *No errors, the longest prompt had 1,461 tokens, and nobody said the same line twice.*
- [ ] **Keeping away with Qwen** — Needs the GPU:
   - [ ] After a slap, do characters keep away, ask for space or carry on, and do they give the right reason?
   - [ ] Do they turn down an invitation to a place where that person was last seen?
   - [ ] Do they ever decide that it is over?
- [ ] **Others' plans with Qwen** — Needs the GPU:
   - [ ] Do characters plan something, give a fitting reason and carry it out? *On the last day 10 of 11 plans were carried out. The reasons still need reading.*
   - [ ] Do they tell others about it, and do others use it when they choose or answer an invitation?
- [ ] **Favorite company with Qwen** — Needs the GPU:
   - [ ] Do characters invite the people they like doing something with, and turn down those they do not?
- [ ] **Quests with Qwen** — Needs the GPU:
   - [ ] Do characters form a party, ask for terms and give reasons that fit? *One party of three formed and went on patrol. Too few to judge.*
   - [ ] Do they stay behind in the morning when they are tired or someone unwelcome is coming?

## Internal motivation roadmap

**Goal** — Leave Wizard, Knight, Cleric and Ranger alone for 30 simulated days. Each should choose activities, react to others and pursue personal goals without player commands. Use the [personality and attribute reference](docs/personality/README.md) for existing inputs.

### System, purpose and status

Working means available in the current backend for the stated purpose. Partial means a related capability exists. Prototype means an isolated Scenario Lab rule. Planned means implementation is pending.

| System | Purpose | Status |
|---|---|---|
| Identity and personality | Give each NPC distinct priorities and a stable disposition. | Working — core and learned traits are separate, and each character has a want the player can replace. |
| Emotions and mental state | Make outcomes affect mood, confidence and stress. | Working — events change feelings, which fade toward each character’s normal. |
| Physical needs and self-preservation | Seek food, rest and safety before exhaustion. | Working — NPCs eat, sleep, rest, treat wounds and illness, and hide or flee from danger. |
| Relationships | Track how each character feels about each other character. | Working — directed scores persist and influence votes. |
| Perception and beliefs | Restrict decisions to what the NPC has seen, heard or inferred. | Partial — NPCs have places and know only what they did, saw or were told. Inference is pending. |
| Personal memory | Recall relevant encounters and their consequences. | Working — private episodes fade, important ones stay, and repeats become impressions. |
| Values and interests | Weight competing needs according to character traits. | Partial — interests affect votes and ambitions inform dialogue. |
| Simulation clock and scheduler | Advance time, queue events and finish activities. | Working — time and pending events persist, and each result applies once. |
| Needs and desires | Calculate what each NPC currently lacks and wants to satisfy. | Partial — hunger, tiredness, illness and loneliness drive choices. There is no separate list of needs. |
| Personal goals | Persist priorities, progress and interrupted plans. | Working — one goal at a time, with progress that survives interruptions and restarts. |
| Utility scoring and planning | Compare feasible activities and select the next action. | Working — a local model chooses among possible actions. Scores are the fallback without a model. |
| Autonomous actions | Initiate training, rest, study, work, help and social contact. | Working — with or without a model, NPCs choose activities, talk, help, trade favors and make up. |
| Consequences and self-reflection | Learn from outcomes and adjust future priorities. | Partial — events change traits and goals can be given up. NPCs do not review their own behavior. |
| Loop prevention | Stop repeated interactions and rapid goal switching. | Working — chats, requests, apologies and wishes for distance all have limits. |
| Dialogue | Express decisions in each character’s voice. | Partial — all four speak from their own knowledge in the Scenario Lab and Simulation. The Campfire page still uses the older Wizard and Knight dialogue. |
| Simulation inspector | Inspect needs, goals, decisions and activity history over time. | Working — the Simulation, Knowledge and Why? pages show state, goals, reasons, memories and what led to a decision. |

### Implementation order

Module outlines are available in [simulation](simulation/), [motivation](motivation/) and [actions](actions/). The clock, event queue, solo activities and activity scoring work and appear on the Simulation page. Unfinished operations raise `NotImplementedError`.

1. **Time and perception** — `simulation/clock.py`, `scheduler.py`, `events.py`
   - [x] Persist the in-game clock and pending events. Process simultaneous events in a stable order and apply each event once across restarts.
   - [x] Give each NPC a location, observations and private memories. Test that an unseen injury cannot trigger help until someone reports it.
2. **Needs and desires** — `motivation/needs.py`, `desires.py`
   - [ ] Track urgency from 0 to 100 for survival, rest, safety, belonging, affection, recognition, competence, autonomy, purpose, curiosity, wealth, justice and achievement.
   - [ ] Derive priorities from traits, current state, relationships and relevant experiences. Avoid counting fatigue twice when deriving a need for rest.
   - [ ] Start with physical updates every 10 simulated minutes and motivation reviews every 30 minutes. Reassess after significant events. Treat these intervals as tuning values.
3. **Goals and decisions** — `motivation/goals.py`, `utility.py`
   - [x] Persist each goal’s owner, reason, priority, progress, status and expiry. Support pausing, resuming, completing and abandoning goals. Built as step 18, without priorities. Goals wait during other activities instead of being paused.
   - [x] Filter unavailable actions before scoring expected need satisfaction, preferences, social effects and costs. Record why the chosen action won. Allow idle time. Preferences and costs are scored directly, without separate needs.
   - [ ] Test a training interruption. The Knight may negotiate a delay, pause for an emergency and resume afterward without losing progress.
4. **Actions and feedback** — `actions/` and `simulation/consequences.py`
   - [x] Implement training, studying, gathering, eating, resting, helping and socializing. Define duration, requirements, cost and effects for each.
   - [x] Reduce satisfied needs, apply fatigue and update relationships only for relevant participants. Review repeated outcomes for gradual personality changes. Lasting traits change after repeated events, not after routine activities.
   - [x] Add cooldowns, diminishing returns, interruption thresholds and goal expiry. Enforce the [conversation safeguards](#loop-prevention-belongs-in-the-backend). Keep routine simulation independent of inference.
5. **Autonomous Simulation page** — Campfire
   - [x] Add play, pause, single-step, speed controls and a 30-day batch run. Show the selected NPC’s needs, active goal, progress, ranked alternatives and journal. Batch runs longer than a day are only in test scripts.
   - [x] Compare runs from the same starting snapshot without overwriting the player’s save. The Compare page does this without a model.

### Acceptance checks

- [x] Run four NPCs for 30 days without player input or model calls. Report activity counts, time spent idle, goal outcomes, relationship changes and repeated actions per NPC.
- [x] Verify needs stay in bounds, activities respect resource limits and no NPC gets trapped in a permanent refusal, training or conversation loop.
- [x] Compare an uninterrupted run with a save and restart on day 15 using the same initial state and seed. Verify identical final state and no duplicate effects.
- [ ] Replay a shared defeat. Explain differences in the NPCs’ next choices from their scores. Change one trait and compare results to check that behavior follows the inputs. *Changing one trait works on the Compare page, and changing a fact for a model works on the Why? page. The shared defeat is still open.*

## Architecture diagrams

- [Backend architecture](docs/architecture/01-backend.svg)
- [Individual character architecture](docs/architecture/02-characters.svg)
- [Memory and reconciliation](docs/architecture/03-reconciliation.svg)
- [Directional relationship graph](docs/architecture/04-relationships.svg)
- [Party decision engine](docs/architecture/05-party-choice.svg)
- [Loop prevention](docs/architecture/06-loop-prevention.svg)

## Backend architecture

```mermaid
flowchart TD
    P[Player request] --> E[Event dispatcher]
    W[Scheduled event] --> E
    E --> C[Build one character's view]
    DB[(SQLite · world, memories, bonds, progress)] -->|Known facts only| C
    C --> R[Rules engine · goals, boundaries, valid actions]
    R --> G{New decision allowed?}
    G -->|Repeat or budget exhausted| S[Reuse outcome or stay silent]
    G -->|Yes| D{Needs language or judgment?}
    D -->|Routine action| A[Backend selects action]
    D -->|Yes| L[Selected GGUF via llama.cpp]
    L -->|Action ID and dialogue| V{Valid reply within deadline?}
    V -->|No| F[Use authored fallback]
    V -->|Yes| T[Commit allowed effects once]
    F --> T
    A --> T
    T -->|Save event and outcome| DB
    T --> O[Return result and end turn]
    S --> O
    classDef engine fill:#dbeafe,stroke:#2563eb,color:#172554
    classDef model fill:#ede9fe,stroke:#7c3aed,color:#3b0764
    classDef guard fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef endnode fill:#ccfbf1,stroke:#0d9488,color:#134e4a
    class E,C,R,A,T engine
    class L model
    class G,V,D guard
    class O,S endnode
```

Saving an event does not trigger another turn. Only the dispatcher can start one. It carries the same four-line allowance across all autonomous speakers in an encounter.

### Example — Wizard and Ranger

```mermaid
sequenceDiagram
    participant P as Player
    participant B as Backend
    participant M as Local model
    participant S as SQLite
    P->>B: Relay Ranger's apology to Wizard
    B->>S: Read incident and current boundaries
    S-->>B: Wizard wants one rest period
    B->>M: Express her request in character
    M-->>B: Please give me tonight to myself.
    B->>S: Record apology and pending rest once
    B-->>P: Wait until morning or change topic
    P->>B: Send the same apology again
    B-->>P: Rest still pending. No model call.
    Note over B,S: Morning event confirms uninterrupted rest
    B->>S: Unlock follow-up once
    P->>B: Ask Wizard if she is ready to talk
    B-->>P: Offer reconciliation or more time
    P->>B: Choose reconciliation
    B->>S: Resolve conflict and retain memory
    B-->>P: Shared activities available again
```

### First milestone also covers unresolved conflict

In the ProjectNF opening, Lumi asks for space (00:01), the journal shows Yayo slapping her during an argument (00:09), and she asks why Yayo hit her (00:15). The intended scheduling behavior is that Lumi avoids sharing a place with Yayo while she still wants distance.

- [x] Save the incident once with participant IDs and time. Link Wizard's personal memory to it. Track her current wish for distance separately from mood, friendship and the historical record. Built as step 20.
- [x] Before choosing an activity or answering an invitation, check who Wizard expects at that location during that time, including people outside her party. Check active boundaries even when the incident falls outside the three memories retrieved for dialogue.
- [x] If Ranger is expected, let Wizard keep her own plans, suggest another time or go elsewhere. If Ranger arrives unexpectedly, let Wizard ask for space or leave when she notices. She need not retell the incident every time.
- [x] Let Wizard reconsider after an apology or later interactions. Neither an apology nor a better mood automatically clears the boundary. If she decides she is comfortable again, keep the memory.
- [x] Test the same invitation with Ranger present, absent and scheduled later. Only the known overlap should trigger avoidance. Repeat after a restart and after several unrelated events. Verify that Cleric can still attend with Wizard. *“Scheduled later” is tested without a model.*

### Player-led reconciliation and continued progress

- [ ] Keep private chat open with each character. If Wizard declines to discuss the incident, allow other topics and show a useful next step, such as asking Ranger to give her space.
- [ ] Let the player hear both perspectives separately, encourage Ranger to acknowledge the slap and offer an apology, then ask Wizard whether she wants to hear it. No shared location is required.
- [ ] Give Wizard a concrete request, such as one uninterrupted rest period. Track whether Ranger respects it. When it is fulfilled, offer a follow-up through the player. Show when that follow-up becomes available.
- [ ] For this scenario, an acknowledged apology, honored request and willing follow-up unlock a guaranteed forgiveness option. The backend tracks these steps and the model voices the outcome. Repeated apologies grant no extra progress. A declined conversation can be reopened later. *Between characters: an apology, a day of space and amends count toward forgiveness, but it is never guaranteed.*
- [x] Track forgiveness independently in each direction when both have grievances. In the slap example, Wizard owes no reciprocal apology. Keep forgiveness, restored trust and willingness to work together separate.
- [ ] Keep required objectives reachable through separate assignments or staggered visits. When cooperation is essential, offer a temporary truce through private chat without requiring full forgiveness.
- [ ] Test both routes from the same saved conflict. Complete an objective while they remain apart. Then reload, reconcile through private chats, and verify Wizard can share a location with Ranger again while remembering the slap. Repeat with the model offline and after a restart midway through repair.

## 1. Choose and measure the local model

Select a local GGUF using the [Campfire dashboard](docs/models.md#choosing-a-model). The dashboard manages one llama.cpp process and supplies an authenticated local endpoint.

- [ ] Record the llama.cpp build, model filename, quantization and revision for each benchmark.
- [x] Test one request at a time with 2,048 tokens of context, a 96-token response limit and reasoning disabled.
- [x] Verify structured replies using `response_format.json_schema`. Check the action against the backend vote and evaluate both lines separately from scripted replacements.
- [ ] Measure cold start separately. After warm-up, record peak VRAM, GPU residency, time per speaker and total time for three replies. Target p95 under 5 seconds per invitation. This is a proposed target, not a measured result.
- [ ] If slow, shorten prompts first, then compare a smaller GGUF using identical cases. If dialogue quality is weak, try two contrasting examples per personality before changing models.

## 2. Define the characters and what they know

- [ ] Give each member a stable ID, values, speech style, current goal, fatigue, and trust in the player. Store directional relationships separately. The elf can care deeply about the fighter without that feeling being mutual.
- [ ] Start with Scout, a protective elf who speaks bluntly, Knight, a duty-driven fighter who downplays exhaustion, and Rogue, a practical scout who negotiates pay.
- [x] Separate actual conditions from observations. Knight knows his fatigue. Scout only knows what he witnessed or heard. Record source, time and whether an observation has been superseded.
- [ ] Define the invitation with roster, danger, pay per member and departure time. Give each revision its own ID.

### Character growth over time

- [ ] Track mood, confidence by activity and long-term traits separately. Mood tends toward baseline over in-game hours. Confidence changes with relevant experience. Lasting traits such as caution shift slowly after patterns across several missions. *Built, except that confidence is one value, not one for each activity.*
- [ ] Interpret each outcome from the character's perspective. A mage who saved the team during a failed quest can feel sad about the loss and more confident in protective magic. A knight who blames poor preparation may start requesting supplies.
- [ ] Apply each outcome once by event ID. Persist changes and their causes. Review new evidence weekly in game time, limiting a trait change to two points per review on a 100-point scale. This is an initial tuning value. Never count the same evidence twice. *Each event counts once. There is no weekly review.*
- [ ] Feed current state into decisions before dialogue. Low confidence can prompt a request for a safer role, training or a trusted teammate. Always offer an achievable recovery activity outside the failed quest.
- [ ] Test the same invitation before and after three failed dungeon runs. The discouraged mage asks for support. Helping villagers lifts mood, practicing wards rebuilds relevant confidence, and a successful rescue makes a return plausible. A sustained pattern of safer choices can leave the mage more cautious even after recovery.
- [ ] Verify that rest alone does not erase learned caution, unrelated chores cannot maximize combat confidence, and replaying a saved outcome causes no extra change.

### Companion preferences across activities

- [x] Store preferences by character, companion and activity. The mage may trust the knight in combat but prefer the scholar for research. The knight decides independently. Keep personal affection separate from role benefits such as protection.
- [ ] For a player invitation, evaluate the actual roster. For automatic planning, compare feasible rosters and include staying home. Check availability and firm boundaries first. A favorite companion cannot cancel an unresolved refusal to share a location.
- [ ] Score each feasible option once from the same snapshot. Start with willingness for the task, add relevant companion and role bonuses, subtract fatigue and risk. Cap the total companion bonus so larger groups do not always win. Use a stable tie break. Avoid asking characters to repeatedly choose each other.
- [ ] Distinguish a preference from a condition. If the mage is already willing, accept without the knight. If protection is essential, name that need and allow another qualified defender. Never change the player's roster without consent.
- [ ] Test a mixed case. The mage prefers the knight, the knight prefers the ranger, and the ranger refuses to share a dungeon with the mage. Exclude the trio, check each pair independently and require consent from every member. If no pair agrees, return the unmet needs and end the turn.

| Mage's choice | Expected behavior |
| --- | --- |
| Dungeon, knight and scholar both available | Prefer the knight for protection |
| Library, same companions available | Prefer the scholar for research |
| Easy trip, knight resting | Accept another suitable companion |
| Dangerous trip, knight absent | Accept a different defender if protection is sufficient |
| Knight present alongside someone the mage is avoiding | Decline that roster and suggest a separate trip |

## 3. Make the decision explainable

- [ ] Evaluate each member independently from the same snapshot. Compare duty, personal risk, concern for others and compensation. Record the strongest motive and evidence behind each available response.
- [ ] Calibrate the first case with Knight at 80/100 fatigue, willing to work until 90. Scout saw him stumble after a night shift. With a strong bond, Scout insists on rest. With a weak bond, he can express concern and still join.
- [ ] Let the backend enforce eligibility and firm boundaries. For close calls, let the model choose among allowed options such as accepting, requesting a delay or declining. Give each option a reason and a concrete condition for reconsideration.
- [ ] Validate the choice against the offered IDs. On timeout, invalid choice or contradictory dialogue, use the highest-ranked valid choice and a short authored line. Never apply state changes from generated prose.
- [ ] Require all invited members to accept the same revision. Return each decision, public explanation and proposed remedy. Keep private scores and evidence in a separate debug record.

### Loop prevention belongs in the backend

- [ ] Before calling the model, compute allowed actions and a stopping condition. If no action is available, end the exchange. Generated dialogue cannot schedule another model call.
- [x] Track speaker, recipient, topic or incident, action ID and relevant facts. Treat paraphrases of the same apology as one action. New message IDs, elapsed ticks and unrelated events do not reset this check. A fulfilled request or a changed roster can reopen the relevant decision.
- [ ] Persist the last outcome and pending next step. For repeated player requests, return the existing outcome and how to change it without calling the model or applying effects again. Keep other chat topics available.
- [x] Stop an autonomous exchange before repeating an action in the same state, including alternating cycles such as offer → refusal → offer. As a backstop, allow at most four NPC lines per encounter across all speakers. Resume scheduled activity or wait for player input. Do not start a new encounter on the next tick without a fresh trigger. The limit is six lines.
- [ ] Limit each reply to one generation attempt with a timeout and output cap. On invalid, repetitive or stalled output, use a short authored line for the selected action or silence for optional chatter. Never ask the model to keep trying until it agrees. *Lines are capped and time out. An invalid reply gets one more try, then scores take over.*
- [x] Store reconciliation milestones once per incident. When a promised rest period ends, unlock the follow-up once. The model cannot invent extra conditions, undo completed steps or keep requesting more rest for the same incident.
- [ ] Record stop reason, model call count and state changes. Test with a fake model that always apologizes, alternates two actions, times out or keeps refusing after repair. Across 100 idle ticks and a reload, expect no retrigger, duplicate effects or loss of progress. Verify a genuinely new incident and an unrelated player question still work.

## 4. Support negotiation and memory

- [ ] Asking why reuses the stored decision. Repeating an unchanged invitation cannot reroll a refusal. *The Why? page shows the saved decision.*
- [ ] Advancing time for rest reduces fatigue. Give witnesses a fresh observation when Knight returns rested. Reassess a revised invitation using the new evidence.
- [ ] Let the player replace Knight or raise pay. More money can resolve Rogue's pay objection while leaving Scout's safety concern intact.
- [ ] Store events and decisions in SQLite. Apply trust changes once per consequential event, such as honoring a promised break. Retrieve up to three relevant memories per speaker. Verify a restart preserves decisions and trust.

## 5. Second milestone — A day at the guild

The second ProjectNF clip shows these behaviors. The backend tasks below are proposed ways to produce them. The footage does not establish how the original system uses an LLM.

| Video time | Visible behavior | Backend task |
| --- | --- | --- |
| 01:15 | Lumi declines Kai's help walking. The log shows separate intimacy, trust and romance indicators. | Track directed relationships by dimension. Let the recipient decline care even when the initiator means well. |
| 01:40 | Lumi says she will keep her schedule. Her activity is marked autonomous. | Record who chose each activity and let a character keep an existing commitment when the player suggests a change. |
| 03:20 | Kai compliments Yao during travel. The player can accept or decline. | Support a pending interaction with a recipient, response options and a single resolution. |
| 07:20–08:40 | The group visits a tavern. Yao jokes with Lora and later offers her a bouquet at the lodge. | Keep identities and relationship history across locations, including people outside the original party. |

- [x] Advance a simulation clock to the next activity or encounter. Track location, availability and activity end time per character. Resolve routine time passage locally without model calls.
- [x] At a shared activity, select at most one plausible interaction from observed needs, past encounters and personal goals. Allow silence. Suppress repeated offers after a refusal until circumstances change.
- [ ] Route the response to the player for a controlled recipient or to the recipient's own decision process otherwise. Record the outcome once, including witnesses and any relationship changes.
- [x] Generate the activity journal from recorded events. Reuse that history for future decisions. Never treat a line of generated dialogue as proof an action succeeded.
- [ ] Test one unattended morning. A character notices fatigue and offers help, the coworker declines, both keep their schedules, and the same offer does not repeat. Later, the protective character may still refuse a dangerous trip. Declining help does not prove recovery. *The help and refusal part is tested. The dangerous trip afterwards is not.*
- [x] Repeat with the characters in different locations. No offer occurs and neither learns the other's condition without a separate report.

## 6. Invitation acceptance checklist

Run each case ten times. Require every binding decision to respect the rules after validation. Review raw model replies separately so fallbacks cannot hide failures. Aim for at least 95% usable replies without fallback. Check English and Korean separately if both are desired.

| Change from baseline | Expected result |
| --- | --- |
| Baseline with adequate pay and low danger | Knight accepts, Scout objects on Knight's behalf, Rogue accepts |
| Scout never observed or heard about fatigue | Scout has no fatigue objection and reveals no hidden information |
| Only Scout's bond with Knight is weaker | Scout can warn and join |
| Knight rests and Scout sees him recover | The objection clears |
| Knight stays home | Scout can join Rogue |
| Double the already adequate pay | Scout still protects Knight |
| Offer Rogue too little after Knight rests | Rogue counters with a pay request |
| Repeat the same request after restart | Same decision, no duplicate trust change |
| Model offline | Valid decisions and authored explanations still return |

**First deliverable after planning** — A local model evaluation report with example replies, failure counts, latency and GPU memory. Use those results to select a model before implementing the full simulation.
