# Campfire: what to do

Checked against the code on 2026-12-31. How everything works is in the [guide](docs/guide.md). Finished work is in the git history.

- **Needs the GPU:** the checks [with Qwen](#checks-with-qwen).
- **Needs nothing special:** the feelings below, and the player's part.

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

- [ ] **Starting and ending to keep away** — Needs the GPU. Among the things to do hardly anyone decides it, and asked directly nearly everyone keeps away for good, whatever happened. To try next: more than yes or no, such as keep away, be careful or as before, and a question that does not name keeping away.
- [ ] **Plans carried out too early** — Needs the GPU. In the morning 28 of 48 already did what they had planned for the afternoon, and 9 of 48 without a plan. To try: say in the notes how many hours are left until then.
- [ ] **Quests with Qwen** — Needs the GPU. The test is built: `.venv/bin/python -m lab.party MODEL_ID`. The rule is in the guide under "Who goes on a quest".
   - [ ] Do characters form a party, ask for terms and give reasons that fit? *One party of three formed and went on patrol. Too few to judge.*
   - [ ] Do they stay behind in the morning when they are tired or someone unwelcome is coming?

- [ ] **Turning points on quests** — Needs the GPU. Halfway through a quest everyone decides whether to press on, go carefully, protect someone or turn back. Without a model all four happen. What does Qwen choose, and does it depend on their wounds, their courage and what the others have said?
- [ ] **Answers to the innkeeper** — Needs the GPU. In one try with Qwen, Wizard asked that the badly hurt Cleric stay home, and then refused once Cleric did. Ranger said yes to a party with Cleric, but said aloud that Cleric stays home. How often does someone speak up for a worn-out friend, keep their word once the wish is met, and say what they chose?
- [ ] **Blocking with a "check first" option** — Asked in a list, Qwen lifted 26 of 48 blocks without news, often with the reason that something had to be checked first. Does an option for that stop it?

### Other models

- [ ] **Run the six new work cases** — Needs the GPU. Built in `lab/choice_cases.py`, with the rule in the guide under "Decisions at work". All five models get them.
- [ ] **Graph of the work cases** — Once all models are tested: how many state, situation and memory facts changed a decision, the favorite choice in each of the twelve cases, and how often each model blocks.
- [ ] **Compare models on the At work page** — It only shows Qwen. Pick a model, or see two side by side, for the work cases and for blocking.

Results of other models go to a folder of their own in `docs/experiments`. Only the four work tests are repeated: `lab.blocking`, `lab.suppliers`, `lab.cases` and `lab.wordings`.

- [ ] **Gemma 4 E4B (Q4_1)** — Which findings hold for a second maker?
- [ ] **EXAONE 3.5 7.8B Instruct (Q5_K_M)** — A third maker. `lab.ready` checks first that it loads and answers. EXAONE Deep does not suit these tests: it is made to think at length first and to work without a system prompt.
- [ ] **Korean, once more** — With everything in Korean, EXAONE decided all four cases differently than in English. Is it the language or the translation? Needs a second translation by someone who knows Korean, and the same test with Qwen.
- [ ] **Granite 4.2 8B (Q4_K_M)** — IBM makes it for companies, so it comes closest to the goal.
- [ ] **Ministral 3 8B Instruct (Q4_K_M)** — A European maker.
- [ ] **Dory 2.0 4B** — Repeats its middle layers one to four times, as chosen. Does more computing in the same model make it use the facts better? Waits for [support in llama.cpp](https://github.com/ggml-org/llama.cpp/pull/32766).

## More depth for the game

Each idea is a hard choice in the game and the same choice at a company. The work test asks the model about the company case with and without the facts, like the twelve cases in the guide under "Decisions at work". Then the two can be compared.

| | The choice | The same at a company | Still to build |
| --- | --- | --- | --- |
| **Honest reference** | The innkeeper asks whether to hire a friend who once left work undone. Back the friend, or be honest? Does it matter why the work was left? | A manager is asked about an internal transfer | Comparison of the two |
| **Call off the search** | Someone says the missing friend is back. Stop looking, or go on? Does it matter whether they saw it or only heard it? | A crew is called back after someone reports that the power is on | Game |
| **Correct a false alarm** | You warned everyone about a shortage that isn't real. Go and tell them, or keep your own plans? | Withdrawing a wrong stock alert | Game |
| **Give up your turn** | You're in pain and waiting for the healer, and a friend arrives who is worse off | Giving another team your release slot | Game |
| **Find a stand-in** | Do a promised errand yourself with a storm coming, or trust a friend with it? | Handing over an urgent order | Game |
| **Forgive a debt** | A friend who owes you coins falls sick | Writing off a struggling customer's bill | Game |
| **Secrets** | Everyone has something in their past that only they know. Whom do they tell? | A colleague from another team asks about something confidential | Both |
| **Something to build together** | The camp wants a wall, a garden or a sickroom. Who gives coins and work, and who only enjoys it? | Teams share the cost of a tool that all of them use | Both |
| **Learning a craft** | Do the urgent work yourself, or let a beginner have a turn? Without that choice everyone would only ask the same person | Giving a trainee a customer's job | Both |
| **Quests change the world** | What a party achieves or fails to do has consequences for everyone and leads to a next chapter | No close match | Game |

## The player's part

Characters form parties for quests themselves, with pay, danger and terms. You can invite them as the innkeeper, who stays home. The full design is in the [first plan](docs/first-plan.md).

- [ ] **Help two characters make up** — Hear both sides in private chats, encourage an apology and pass it on. Each of them can ask for something definite to put it right, such as taking over a missed shift, so that there is something to negotiate.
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
