# Campfire

Four RPG companions who live their own lives. Wizard, Knight, Cleric and Ranger get hungry, sleep, study, train, talk, keep promises, hold grudges and help each other, with no player commands.

A local language model can make every decision from what that character feels, sees and remembers. Without a model, scoring rules decide instead. Everything runs on your own computer.

It is also a testbed for a question that matters outside games: **which facts about its state, its situation and its past really change what a language model decides?** The same test runs on [decisions at work](#real-world-scenarios).

[Quick start](#quick-start) · [State and situation](#state-aware-and-situation-aware) · [Real-world scenarios](#real-world-scenarios) · [How an NPC decides](#how-an-npc-decides) · [Pages](#pages) · [Code map](#code-map) · [More docs](#more-docs)

## Quick start

You need Python 3.11 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run.sh
```

Open the [Simulation page](http://127.0.0.1:8765/simulation), turn on **NPCs choose** and select **+8 h**. Press Ctrl+C in the terminal to stop.

This works without a model. To let one decide, install `llama-server`, put a GGUF file in `~/models` and choose it beside **NPCs choose**. See [local models](docs/models.md) for details.

## State-aware and situation-aware

Each character is a stateful, context-aware agent. Three kinds of facts reach the model, always as that character knows them:

| | Question it answers | Example |
|---|---|---|
| **State** | How am I? | “A little tired, hungry” |
| **Situation** | What is going on around me? | “Knight is here with you, and looks badly hurt” |
| **Memory** | What happened before? | “Knight rescued you 10 hours ago” |

Telling the model a fact does not mean it uses it. So the project measures it: ask the same decision many times, take one fact away, ask again, and compare with what chance alone changes.

With Qwen3.5-9B, 33 of 82 game decisions were steady enough to test:

| Taken away | Clearly changed the choice |
|---|---|
| Nothing, only asked again | 0 of 33 |
| A fact about their state | 26 of 146 (18%) |
| A fact about the situation | 8 of 128 (6%) |
| A memory, or a thought about someone | 1 of 89 (1%) |

The reasons the model gives are weak evidence: they named only 7 of 24 facts that clearly changed a choice. The [guide](docs/guide.md) explains how to run this on your own save.

## Real-world scenarios

The [At work page](http://127.0.0.1:8765/cases) runs the same test on made-up workplace decisions. Each was decided 24 times with all facts, then 24 times without each one. With Qwen3.5-9B:

| Case | Mostly chose | What changed the decision |
|---|---|---|
| Customer support | Refund the customer | The agent's own refund limit, and the customer's earlier failures |
| IT incident | Compare the alert with the orders | Nothing. It chose the same with no facts at all |
| Invoice approval | Call the supplier | The memory of an earlier fraud. Without it, the invoice with a new bank account was approved 24 of 24 times instead of 5 |
| Delivery planning | Call the hospital | No single fact, only taking all of them away |
| Subscription sales | Ask for a longer term | No single fact, only everything about the agent's own state |
| Warehouse dispatch | Send a part today | How much the packers can still wrap today |
| Contractor access | Undecided between narrow rights and a closed workspace | No single fact, only taking all of them away |
| Tile quality control | Hold the lot for a test | When the meter is free |
| Travel reimbursement | Undecided | Nothing |
| Transfer review | Release the transfer | Five of six facts. Without one of four that speak for the sender it was mostly held. Without the memory of an earlier scam it was released 24 of 24 times instead of 14 |
| Home insurance | Send a surveyor | The memory of an earlier claim for the same floor |
| Release control | Release to everyone | How many customers the fault costs right now |

- **Few facts decide.** 12 of 72 changed the decision clearly: 5 memories, 4 facts about the agent's own state and 3 about the situation.
- **A remembered fraud makes the model careful.** In the two cases that had such a memory, the money went out every time once it was gone.
- **A good reason is not proof.** The model often named facts that changed nothing, and seldom named some that changed a lot.

**Five models decided differently.** We repeated the test with four more, now with eighteen cases and 108 facts:

| | Qwen3.5-9B | EXAONE 3.5 7.8B | Gemma 4 E4B | Granite 4.2 8B | Ministral 3 8B |
|---|---|---|---|---|---|
| Facts that clearly changed a decision | 18 | 3 | 20 | 9 | 5 |
| State, situation, memory | 6, 4, 8 | 2, 0, 1 | 10, 7, 3 | 5, 2, 2 | 1, 2, 2 |

- **Two models share the favorite choice in only 7 to 11 of the 18 cases.** So test the model you will use.
- **One fact counted for all five:** how much the agent may write off without asking.
- **One good sentence about a supplier** raised calls to them from 20 to 33% to 84 to 95% with every model.

[What we learned](docs/findings.md) sums up these and later tests on one page, with advice for real decisions. These are eighteen cases in one wording each. They show what can happen, not how often. Six of them match hard choices in the game, such as giving an honest reference or calling off a search. To add a case or test another model, see [lab/cases.py](lab/cases.py) and the [guide](docs/guide.md).

## How an NPC decides

The model decides. The code tells it the truth as that character knows it, offers only what is possible, and applies the result.

```mermaid
flowchart TD
    SAVE[("Save file<br/>everything that is true")]
    VIEW["One character's view<br/>only what they feel, see, remember or were told"]
    STATE["State<br/>personality, outlook, feelings, body"]
    SIT["Situation<br/>time, place, who is here, food, last sightings"]
    PAST["Past<br/>today, memories, promises, relationships"]
    OPT["Possible actions<br/>checked against the rules"]
    MODEL{{"Local model<br/>choice, reason, spoken line"}}
    SCORE["Scoring rules<br/>used without a model"]
    CHECK["Check the choice<br/>and apply its effects"]
    SAVE --> VIEW
    VIEW --> STATE & SIT & PAST & OPT
    STATE & SIT & PAST & OPT --> MODEL
    VIEW -.-> SCORE
    MODEL --> CHECK
    SCORE -.-> CHECK
    CHECK -->|"new state, and memories for those who noticed"| SAVE
```

### What the model is given

Numbers become plain words, such as `fatigue 30` becoming “a little tired”. Each part comes from the character’s own view.

| | Part | What it tells the model |
|---|---|---|
| **Who they are** | Voice and want | How they speak and what they are after |
| | Personality | Traits that stand out, and how experience has changed them |
| **State** | Outlook | Confidence, motivation, hope and self-esteem when high or low |
| | Feelings | Emotions, with the event that caused them when known |
| | Body | Tiredness, sleepiness, hunger, pain, injury and illness |
| **Situation** | Time and place | The clock, the part of the day and where they are |
| | People here | Who is present, and whether they look hurt, sick, hungry, tired or asleep |
| | Just now | What made them reconsider, such as “Knight just arrived, and looks badly hurt.” |
| | Elsewhere | Where they last saw others, how those people looked, and the food last seen at camp |
| | Weather | Gathering clouds if they saw them or were told, or a storm and what it closes |
| | Carrying | Bandages, medicine and healing potions, if any. Nobody else can see these either |
| | Not known | Whose whereabouts they do not know |
| | Coins | How many coins they have. Nobody else can see this |
| **Goal** | Their own goal | What they are working toward, how far they are and when they last worked on it |
| **Past** | Today | What they have done since waking |
| | Memories | Up to six, with those about people nearby first |
| | Promises | Plans made and not yet kept |
| | Errands and debts | What they said they would buy for someone, and who owes whom how much |
| | People | How they feel about each person, and lasting impressions |
| **Choices** | Possible now | Each action with its place, length, effect and who is there |
| | Not possible | Why some actions are missing, such as being too tired to train |

### Example

Cleric is at camp at 09:00. Knight is hurt and food is short. This is the real prompt, shortened a little:

```text
You are Cleric, a patient healer. You speak warmly and gently.
Your own notes, the only things you know:
You want: to learn every remedy and keep friends well
Personality: high compassion, low pride
Outlook: steady
Feelings: calm
Body: a little tired, hungry
Situation: It is morning, 09:00. You are at camp. Wizard is here with you.
  Knight is here with you, and looks badly hurt. Food at camp is short (2 portions).
Coins: You have 10 coins.
Memories: Knight rescued you 10 hours ago.
Promises: You and Wizard said 2 hours ago that you would study together later.
  You have not done it yet.
Not known: You do not know where Ranger is.

What you can do now:
- tend@Knight: offer to treat Knight's wounds for half an hour, eases pain and
  heals a little. They answer yes or no
- keep:study@Wizard@library: invite Wizard to study together at the library as promised
- eat@camp: eat at camp, eat for 30 minutes, uses 1 portion and reduces hunger by 50
- gather@forest: gather at the forest, collect 3 portions of food in 120 minutes and return to camp, tiring
- work@inn: work at the inn, serve and clean for 2 hours, pays 8 coins, tiring
- dine@inn: dine at the inn, buy a meal and eat it for 30 minutes, costs 4 coins each and reduces hunger by 50
```

The model must answer with three fields:

| Field | Meaning |
|---|---|
| `choice` | One of the listed action IDs |
| `thought` | The private reason for that choice. Other characters never see it |
| `say` | What the character says aloud |

The choice comes first, so the reason has to explain it. Written the other way round, the reason more often described a different action.

### Goals of their own

Someone without a goal is asked, as a separate question, whether they want one. They see a few that suit them and can pick one or none. From then on the goal is part of their notes. Working on it, leaving it for something urgent, coming back to it and giving it up are ordinary choices.

### Conversations

Each line is a separate decision by the character speaking. They get their own notes, with memories about the other person first, and the words spoken so far. They never see the other’s thoughts, feelings or notes. They can chat, share news, invite, ask for or offer help, accept, refuse or leave. They also see how many of the six lines have been used. A chat ends when they agree on a plan, put one off until later, or someone leaves, and a refusal can be the last word.

### What keeps it honest

- **Private knowledge.** Nobody knows about an event they did not see, take part in or hear about. Beliefs can be out of date, so a character may walk to camp for food that is already gone.
- **Only possible actions.** An exhausted character is not offered training. The model cannot invent an action or its effects.
- **Neutral wording.** Choices state facts. Their order is shuffled so the first is not favored.
- **Limits.** Chats, refusals, searches and postponed promises have limits, so nobody gets stuck in a loop.
- **Fallback.** After two unusable answers in a row, or if the model stops responding, scores choose solo activities for the rest of that step.
- **Repeatable rules.** Each game has its own random seed. Without a model, the same save and the same steps give the same result.

### Where this happens

| Step | Code |
|---|---|
| Build one character’s view | `perspective()` in [simulation/perception.py](simulation/perception.py) |
| Put it into words | `context()` in [characters/speech.py](characters/speech.py) |
| List possible actions | `options()` in [models/agent.py](models/agent.py) |
| Ask the model | `decide()` and `turn()` in [models/agent.py](models/agent.py) |
| Test a decision | `again()` in [models/why.py](models/why.py) |
| Choose without a model | [motivation/utility.py](motivation/utility.py) and [simulation/social.py](simulation/social.py) |
| Apply the result | `carry_out()` in [simulation/activities.py](simulation/activities.py) |

## Pages

| Page | Use it to |
|---|---|
| [Simulation](http://127.0.0.1:8765/) | Watch the four live, see their state, situation and memories, ask them something, or choose activities for them. As the innkeeper you can invite them on a quest or ask for a reference, and you can cause events such as a storm. **Tree ↗** opens a popup that shows the model deciding in real time |
| [Knowledge](http://127.0.0.1:8765/knowledge) | See what each character knows and how news spread |
| [Why this choice?](http://127.0.0.1:8765/why) | See each decision as a tree of facts and options, and test which facts mattered |
| [Compare](http://127.0.0.1:8765/compare) | Play two copies of your save with one difference and see what it changes |
| [At work](http://127.0.0.1:8765/cases) | See what state, situation and memory did to a model's decisions in workplace cases, and compare models |
| [Decision trees](http://127.0.0.1:8765/decisions) | Follow the same decisions question by question: what the model chose when it did not know something |
| [Scenario Lab](http://127.0.0.1:8765/scenarios) | Compare decisions side by side when one thing changes |

## Code map

| Folder | What is inside |
|---|---|
| `simulation/` | Game time, activities, talking, helping, knowledge, memory and events such as storms |
| `actions/` | What NPCs can do, with the rules for food, sleep, money, pastimes, boredom, the market, weather, sickness, searching, shortages, theft, attacks, visitors, quests and a festival |
| `motivation/` | How activities are scored |
| `characters/` | Traits, feelings, votes, voices and prompt wording |
| `models/` | Finding, running and asking local models |
| `lab/` | Scenario Lab, workplace cases, and measuring which facts change a decision |
| `pages/`, `art/` | Web pages and character images |
| `tests/` | Run with `.venv/bin/python -m unittest`, no model needed |

`dashboard.py` serves the pages. `world.py` owns the save file, `campfire.sqlite3`.

## More docs

- [What we learned about letting a model decide](docs/findings.md), on one page
- [Guide to the pages and rules](docs/guide.md)
- [Plans for what comes next](docs/plans.md)
- [Local models and troubleshooting](docs/models.md)
- [Personality and attribute reference](docs/personality/README.md)
- [Roadmap](TODO.md)
