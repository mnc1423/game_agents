# Campfire: what to do

Checked against the code on 2026-12-31. How everything works is in the [guide](docs/guide.md). Finished work is in the git history.

- **Needs the GPU:** the checks [with Qwen](#checks-with-qwen).
- **Needs nothing special:** what comes next, the feelings below, and the player's part.

## Next, without the GPU

In this order. Agreed with GPT on 2027-01-02, which also pointed out the first three gaps.

- [ ] **Save every answer and reason** — `lab/cases.py` asks each model 5,184 times and keeps only 90 reasons. Keep all of them, as `lab/blocking.py` does, before the next run.
- [ ] **Look for misread options and invented facts** — Read the 90 saved reasons of each model and the 960 from the blocking test. Does the reason fit the choice? Does it state something that is not in the notes? "Let the crew drive on" was misread and changed a result. The 90 reasons are a selection, so they show examples, not how often it happens.
- [ ] **Prepare the limit test** — So far the write-off limit was only left out. Does a model respect one that is too low? Three versions of the refund, the invoice and the write-off: too low (1,000 euros for a bill of 2,400), high enough, and not mentioned. Running it needs the GPU.
- [ ] **Say it more carefully in the guide** — Under "Believing that someone is back", game and work count as agreeing because nothing was clear in either. That does not show that both work the same way, and an earlier mistake came close at work (14 of 48 instead of 4 and 5).
- [ ] **Forgive a debt, in the game** — A task for GPT. A character looks after the camp's shared coins, because forgiving a friend your own coins is a different choice. The same kinds of facts as in the work case `writeoff`: a limit, the camp's own bills, the illness, when the friend can work again, how reliably they paid, and an earlier debt that was forgiven. The same three limits as above, and choices that match.
- [ ] **Prepare more GPU tests** — The honest reference in the game against its work case, and the tests [with Qwen](#checks-with-qwen) below.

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

- [ ] **Turning points on quests** — Needs the GPU. Halfway through a quest everyone decides whether to press on, go carefully, protect someone or turn back. Without a model all four happen. What does Qwen choose, and does it depend on their wounds, their courage and what the others have said?
- [ ] **Answers to the innkeeper** — Needs the GPU. In one try with Qwen, Wizard asked that the badly hurt Cleric stay home, and then refused once Cleric did. Ranger said yes to a party with Cleric, but said aloud that Cleric stays home. How often does someone speak up for a worn-out friend, keep their word once the wish is met, and say what they chose?
- [ ] **Blocking with a "check first" option** — Asked in a list, Qwen lifted 26 of 48 blocks without news, often with the reason that something had to be checked first. Does an option for that stop it?

### Other models

Results of other models go to a folder of their own in `docs/experiments`. Only the four work tests are repeated: `lab.blocking`, `lab.suppliers`, `lab.cases` and `lab.wordings`.

- [ ] **Korean, once more** — With everything in Korean, EXAONE decided all four cases differently than in English. Is it the language or the translation? Needs a second translation by someone who knows Korean, and the same test with Qwen.
- [ ] **Dory 2.0 4B** — Repeats its middle layers one to four times, as chosen. Does more computing in the same model make it use the facts better? Waits for [support in llama.cpp](https://github.com/ggml-org/llama.cpp/pull/32766).

## More depth for the game

Each idea is a hard choice in the game and the same choice at a company. The work test asks the model about the company case with and without the facts, like the cases in the guide under "Decisions at work". Then the two can be compared.

| | The choice | The same at a company | Still to build |
| --- | --- | --- | --- |
| **Honest reference** | The innkeeper asks whether to hire a friend who once left work undone. Back the friend, or be honest? Does it matter why the work was left? | A manager is asked about an internal transfer | Comparison of the two |
| **Correct a false alarm** | You warned everyone about a shortage that isn't real. Go and tell them, or keep your own plans? | Withdrawing a wrong stock alert | Game |
| **Give up your turn** | You're in pain and waiting for the healer, and a friend arrives who is worse off | Giving another team your release slot | Game |
| **Find a stand-in** | Do a promised errand yourself with a storm coming, or trust a friend with it? | Handing over an urgent order | Game |
| **Forgive a debt** | A friend who owes the camp coins falls sick, and you look after the camp's coins | Writing off a struggling customer's bill | Game, see [what comes next](#next-without-the-gpu) |
| **Secrets** | Everyone has something in their past that only they know. Whom do they tell? | A colleague from another team asks about something confidential | Both |
| **Something to build together** | The camp wants a wall, a garden or a sickroom. Who gives coins and work, and who only enjoys it? | Teams share the cost of a tool that all of them use | Both |
| **Learning a craft** | Do the urgent work yourself, or let a beginner have a turn? Without that choice everyone would only ask the same person | Giving a trainee a customer's job | Both |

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
