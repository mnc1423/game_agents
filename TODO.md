# Campfire: what to do

Checked against the code on 2026-12-31. How everything works is in the [guide](docs/guide.md). Finished work is in the git history.

- **Needs the GPU:** the checks [with Qwen](#checks-with-qwen).
- **Needs Nano Banana:** the Mage and the Ranger in eight directions, and other movements.
- **Needs nothing special:** the feelings below, and the player's part.

## Pictures

- [ ] **Mage and Ranger in eight directions** — Missing: Mage E, NE, N and Ranger S, SE, E, NE, N. Prompts and references are in `art/nb3/wizard` and `art/nb3/ranger`, which are not in the repository. Gemini’s free limit is about 12 pictures at a time. Then fill in `HEROES` in `art/turns.py`, measure the eyes and add both to `TURNING` in `pages/stage.js`. This also brings them to the Knight's size.
- [ ] **Other movements** — Sitting seen from behind, fighting, casting, shooting, praying and lying down, for all four.
- [ ] **Awkward pictures** — Found by GPT and checked by Claude on 2026-12-31.
   - [ ] Sit on the logs, chairs and stools, not in front of or beside them: camp, tavern, library and training ground.
   - [ ] Lie flat on free ground at camp. The Knight seems to float above his shadow.
   - [ ] Guest room: more of the head on the pillow, with the blanket starting at the shoulders.
   - [ ] Nobody helps from behind the fire, as is already so for talking.
   - [ ] Hiding: stand further to the side, so that the one hiding and both health bars can be seen.
   - [ ] Market: do not stop behind the street lamp. Library: not behind the candle.
   - [ ] Signs and speech bubbles do not land on someone else.
   - [ ] Needs drawings: lying down, eating with food in hand, and a sitting Cleric with the finer lines of her standing pictures.
- [ ] **Paint the other places** — Tavern (`inn`, 11 tiles), guest room (6), market (10), library, training ground and forest (11 each). Start with the tavern, to see how a room turns out.
- [ ] **Close-up views still missing** — Deep forest, river, waterfall, old quarry, old mine, ruins and old road.

## Behavior

- [ ] **Errands hardly happen** — In two new three-day Qwen runs they were possible in 18 of 511 decisions and asked for once. Ranger refused. In staged tries, those who said yes bought the medicine in 6 of 8 and delivered it in 7 of 8. So the asking is rare, not the carrying out. Look at how often the chance comes up.
- [ ] **Quests and goals while badly hurt** — Training and hard work below 50 health cost health and add pain and fatigue. Quests and attempts at a goal do not yet.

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
| Anger | Start a quarrel, or train until they get hurt | Partly built: training below 50 health costs health and adds pain. Not tied to anger yet |
| Wounded pride | Try again at once after failing, or refuse help while badly hurt | Trying again while tired or hurt |
| Shame | Avoid the friend they let down instead of saying sorry | Keeping away out of shame |
| Guilt | Give away coins they need themselves | Small gifts of coins after hurting someone |
| Jealousy | Turn down a friend who spent the day with someone else | Seeing it as a slight |
| Loneliness | Agree to something dangerous only for the company | Nothing, only needs testing |
| Gratitude | Follow the one who saved them, even into danger | Nothing, only needs testing |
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
