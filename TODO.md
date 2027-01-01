# Campfire: what to do

Checked against the code on 2026-12-31. How everything works is in the [guide](docs/guide.md). Finished work is in the git history.

- **Needs the GPU:** the checks [with Qwen](#checks-with-qwen).
- **Needs Nano Banana or GPT:** the close-up views still missing. GPT drew Ranger and one view of the Mage in eight directions with the same references and prompts.
- **Needs nothing special:** the feelings below, and the player's part.

## Pictures

- [ ] **More effects from pixelfx** — Healing, a sword cut and a spell are in `pages/pixelfx`. [The others](https://github.com/patch-gg/pixelfx/blob/main/docs/CATALOG.md) worth a try: arrows and hits in an attack, poison, smoke, rain, falling leaves. They are drawn from the side for a figure 38 dots tall, ours are about 50 and seen at an angle, so large ones and rings on the ground need a look.
- [ ] **Close-up views still missing** — Old quarry, old mine, ruins and old road.

- [ ] **Bigger camp** — The model is in `art/iso/bigcamp.py`, with a hill, a brook and a bridge. Missing: painting it with Nano Banana, heights and a larger grid for walking in `pages/stage.js`, and `view` in `pages/places.js` so that the camera follows.
- [ ] **Slimmer logs elsewhere** — Only the camp has them. The others are drawn in `art/painted/things`.

## Behavior

- [ ] **Measure the eight new workplace cases** — They are in `lab/work_cases.py`. `python -m lab.cases MODEL_ID sales warehouse access factory expense payment claim change` takes about 30 minutes, and the At work page shows them afterwards.
- [ ] **Are the days less dull?** — Compare a Qwen day before and after boredom and pastimes with `lab/days.py`. One day takes more than 40 minutes.
- [ ] **How refusals are remembered** — Saying when someone was last asked makes them refuse far more, even after 5 days. Try only the latest answer with its reason, measured with `lab/invitations.py`, and change the notes if that is better.

- [ ] **Errands hardly happen** — In two new three-day Qwen runs they were possible in 18 of 511 decisions and asked for once. Ranger refused. In staged tries, those who said yes bought the medicine in 6 of 8 and delivered it in 7 of 8. So the asking is rare, not the carrying out. Look at how often the chance comes up.

## Feelings that beat good sense

People do things that make no sense when a feeling is strong. The rule for all of these: code makes the feeling real and leaves the pointless choice open with its plain facts. The model decides. It is never told to act irrationally.

| Feeling or past | What they might do | What is missing |
|---|---|---|
| Fear after a bad wound | Drink potions at full health | Built. With Qwen, Wizard did it in 7 of 16 tries and Knight in none |
| Fear after a bad wound | Hide behind a friend, as in the reference video | Built. With Qwen, Wizard did it in 13 of 16 tries after an attack |
| Fear after a bad wound | Hide although the attack is over, or refuse to sleep alone | Hiding in peace, sleeping near someone |
| Fear of a place | Stay out of the forest where they got lost, even when hungry | Built. With Qwen, hungry characters went there in 0 of 48 tries, and in 5 of 48 without the memory. Few went either way |
| Having starved | Eat when full, or hide food from the others | Eating when full is built. With Qwen, two full characters ate anyway in 5 of 24 tries. Missing: a private store |
| Having been robbed | Count their coins again and again, or accuse someone without proof | Checking belongings, accusing on a feeling |
| Grief | Stay in bed, forget to eat, or work without a break | Built. With Qwen, Cleric forgets to eat and asks for comfort (10 of 10). Nobody stayed in bed or overworked |
| Anger | Start a quarrel, or train until they get hurt | Built. With Qwen, Ranger shouts at who slapped them (9 of 10), Cleric talks to them (9 of 10), a tired Knight trains anyway (6 of 10) |
| Wounded pride | Try again at once after failing, or refuse help while badly hurt | Trying again while tired or hurt |
| Shame | Avoid the friend they let down instead of saying sorry | Keeping away out of shame |
| Guilt | Give away coins they need themselves | Built. With Qwen, nobody gave coins in 48 tries. Cleric apologized at once, Knight went training. To try next: after a refused apology |
| Jealousy | Turn down a friend who spent the day with someone else | Seeing it as a slight |
| Loneliness | Agree to something dangerous only for the company | Nothing, only needs testing |
| Gratitude | Follow the one who saved them, even into danger | Built: being protected leaves gratitude. With Qwen it changes hardly anything in a raid: Cleric 6 of 10 instead of 5, Wizard 1 of 10 either way |
| Joy | Spend all their coins at the festival | Things to buy there |

## Action plan

All 23 steps are built: talking and helping, hunger, sleep, work and coins, storms, the market, sickness, someone missing, food shortage, theft, attacks, visitors, festivals, apologies, goals, errands and debts, keeping away, plans, favorite company and quests. The steps from 10 on are described in [docs/plans.md](docs/plans.md).

Checks for every step, repeated each time:

- Existing and new tests pass, and old saves still load.
- A 30-day run without a model gives the same result every time, including after a restart on day 15. Nobody gets stuck or starves.
- NPCs act only on what they know.
- After the last step, run several days with the local model.

### Checks with Qwen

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

## The player's part

Characters form parties for quests themselves, with pay, danger and terms. You cannot invite them or join yet. The full design is in the [first plan](docs/first-plan.md).

- [ ] **Invite characters on a quest** — They accept, refuse, object for a friend or set terms. You can ask why, change the party or the pay, and ask again.
- [ ] **Help two characters make up** — Hear both sides in private chats, encourage an apology and pass it on.
- [ ] **Answer for a character you control** — When someone offers help or a gift, you choose.
- [ ] **Campfire page** — All four talk there the way they do in the simulation. It still uses the older dialogue for Wizard and Knight.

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
