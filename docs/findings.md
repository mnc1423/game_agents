# What we learned about letting a model decide

For anyone who wants a language model to make or prepare decisions at work, and has to choose what to tell it.

We asked a local model the same decision again and again and changed one thing at a time. Unless others are named, it was Qwen3.5-9B. The decisions at work were then repeated with EXAONE 3.5 7.8B, Gemma 4 E4B, Granite 4.2 8B and Ministral 3 8B. What we changed was a fact about its own state, a fact about the situation, a memory, or the way of asking. Part of this was done with [made-up decisions at work](guide.md#decisions-at-work), part in the game Campfire, where four characters live their own lives.

**In short:** most facts change nothing, a few change everything, and the model's own reasons do not tell you which. So test a decision before you rely on it, and keep hard limits out of the model's hands.

## What to do, and why

| Do this | Because | Seen |
|---|---|---|
| **Test which facts matter** by leaving each one out | Only 54 of 540 facts clearly changed a decision, counted over five models: 3 of 108 with one, 20 with another | At work, five models |
| **Test the model you will use** | Two models made the same favorite choice in only 7 to 11 of 18 cases. Most facts that mattered did so with a single model | At work, five models |
| **Tell it what it may decide itself** | This was the only fact that mattered to all five. Told that it may write off up to 3,000 euros, four models wrote off a whole bill 22 to 24 times of 24. Without that line it was 0 to 7 times | At work, five models |
| **Do not take the reason as proof** | A false alarm was named in 71% of the reasons and changed nothing. The time of the next test decided a case and was named once in 48 reasons. Over five models, 39 of the 46 facts they named most changed nothing clearly | At work, five models |
| **Write down how a past case ended,** not only that it happened | "Cleared three payments under another name" changed nothing. Adding that the name had been verified raised approvals from 3 to 23 or 24 of 24. With Gemma it was 15 to 18 instead of none. The other three never approved that payment | At work, five models |
| **Be careful with memories of fraud** | A note about forged invoices stopped nearly every approval, in any wording, whether 2 weeks or 11 months old. An earlier scam made a bank transfer less certain, but most still went out. Without the memory of a fraud, three of five models approved an invoice with a new bank account 16 to 24 times of 24, instead of 0 to 5 | At work, five models |
| **Test in the language you will use** | With everything in Korean, EXAONE decided all four cases differently. A customer who got a refund in 18 of 24 tries in English was told to wait in 24 of 24. Asking only for the reason in Korean changed nothing | At work |
| **Check every good and bad note about a supplier** | In three cases about whom to call, one good sentence raised calls to that supplier from 20 to 33% to 84 to 95% with every model. A bad one lowered them to between 0 and 22%. Where price or time decided, a note mostly changed little | At work, five models |
| **Say what a good experience was about** | Having enjoyed the same activity with someone raised agreement from 10 to 38 of 48. Having enjoyed another one raised it only to 20, which may be chance | Game |
| **Enforce a ban in code** | In the same three cases, suppliers who had let the company down were still called in 28 of 288 tries, once with the reason "I will not call them again". With EXAONE it was 64, with Granite 50, with Gemma and Ministral none | At work, five models |
| **Ask about a block on its own,** not in a list of things to do | In a list, every model blocked some after something harmless (5 to 13 of 48) and lifted blocks though nothing had changed (12 to 37 of 48). Asked directly, none blocked after something harmless and all blocked at least 41 after something serious | At work, five models |
| **Check that a block can also end** | Asked directly, Granite kept 47 of 48 blocks after the cause was gone. Asked which status applies, all five lifted most of them, but blocked about half the time after something light | At work, five models |
| **Offer "find out more first" as an option** | In about half of those 26 lifted blocks the reason said that something had to be checked first. There was no option for it, so the block was lifted at once. Whether the option helps is not tested | At work |
| **Offer a middle answer with care** | "Approved with checks" cut blocks after a small problem from 19 to 2 of 48. It also reopened 21 of 48 blocked cases, with checks, whose cause was still unclear. EXAONE chose it 38 times of 48 after something serious, instead of a block | At work, five models |
| **Check reasons for invented facts** | Some blocks were lifted because "the security risk has been resolved". Nothing in the notes said so | At work |
| **Test a yes or no question with a harmless and a serious case** | Asked directly whether to keep away from someone, the characters said yes 45 to 48 times of 48, after a shout as much as after a slap. In a list of things to do hardly anyone chose it. At work the same kind of question went well, so it has to be tested each time | Game |
| **Read the reasons to check your own options** | "Let the crew drive on" was often taken as driving on to the next job. Once the option named the place, a clear effect of an earlier mistake fell just below the line | At work |
| **Let code hold a task back until it is due** | Characters who had planned something for the afternoon often did it in the morning: 28 of 48, against 9 without a plan | Game |
| **Let code end a status that should end** | Once they kept away from someone, an accepted apology never changed that in 96 direct questions | Game |
| **Keep the last answer with its reason,** not a tally of refusals | A tally with a time led to more refusals, even 5 days later. The last answer and its reason faded as one would hope | Game |

## State, situation or memory?

It depends on the decision and on the model. At work, over five models, 23 facts about the model's own position, 15 about the situation and 16 memories had a clear effect, of 180 each. Qwen relied most on memories (8 of 18), Gemma on its own position (10 of 20). In the game, played with Qwen, a character's own state mattered most (18% of the facts), the situation less (6%) and memories hardly (1%).

One difference may explain it: at work the memories were about the decision itself, such as an earlier fraud in front of an unusual invoice. In the game most were about something else. We have not tested that.

## How sure this is

- **Five small models.** All were compressed to run on one graphics card. Larger ones may decide differently. Rows that do not say "five models" were tested with one, and everything about the game with Qwen only.
- **Made-up cases,** each in one wording. They show what can happen, not how often it does.
- **Chance was measured.** The same question was asked again unchanged, and what counts as a clear change was fixed before most runs: 10 of 24 tries, or 12 of 48. In the decisions at work chance alone reached that once in 90 tries, so a few of the 54 clear facts may be chance.
- **Some expectations were wrong.** We expected a bad note to bring a supplier to mind more often, as in the game. It did not.

## Still open

- Why a direct question about blocking works at work and not in the game. The work cases name a cause and say when it is gone.
- Whether larger models, or the same ones uncompressed, decide the same way.

Every number, with the commands to repeat it, is in the [guide](guide.md). The raw answers are in [experiments](experiments).
