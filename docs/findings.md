# What we learned about letting a model decide

For anyone who wants a language model to make or prepare decisions at work, and has to choose what to tell it.

We asked a local model the same decision again and again and changed one thing at a time. Unless another one is named, it was Qwen3.5-9B. What we changed was a fact about its own state, a fact about the situation, a memory, or the way of asking. Part of this was done with [made-up decisions at work](guide.md#decisions-at-work), part in the game Campfire, where four characters live their own lives.

**In short:** most facts change nothing, a few change everything, and the model's own reasons do not tell you which. So test a decision before you rely on it, and keep hard limits out of the model's hands.

## What to do, and why

| Do this | Because | Seen |
|---|---|---|
| **Test which facts matter** by leaving each one out | Only 12 of 72 facts clearly changed a decision | At work |
| **Do not take the reason as proof** | A false alarm was named in 71% of the reasons and changed nothing. The time of the next test decided a case and was named once in 48 reasons | At work |
| **Write down how a past case ended,** not only that it happened | "Cleared three payments under another name" changed nothing. Adding that the name had been verified raised approvals from 3 to 23 or 24 of 24 | At work |
| **Be careful with memories of fraud** | A note about forged invoices stopped nearly every approval, in any wording, whether 2 weeks or 11 months old. An earlier scam made a bank transfer less certain, but most still went out | At work |
| **Test in the language you will use** | With everything in Korean, EXAONE decided all four cases differently. A customer who got a refund in 18 of 24 tries in English was told to wait in 24 of 24. Asking only for the reason in Korean changed nothing | At work |
| **Check every good and bad note about a supplier** | In three cases about whom to call, one good sentence raised calls to that supplier from 33% to 89%, and a bad one lowered them to about 10%. Where price or time decided, a note changed little | At work |
| **Say what a good experience was about** | Having enjoyed the same activity with someone raised agreement from 10 to 38 of 48. Having enjoyed another one raised it only to 20, which may be chance | Game |
| **Enforce a ban in code** | In the same three cases, suppliers who had let the company down were still called in 28 of 288 tries, once with the reason "I will not call them again" | At work |
| **Ask directly whether to block something,** not in a list of things to do | Asked directly, it blocked 0 of 48 after something harmless and 48 after something serious. In a list it blocked 13 after something harmless, and lifted 26 of 48 blocks though nothing had changed | At work |
| **Offer "find out more first" as an option** | In about half of those 26 lifted blocks the reason said that something had to be checked first. There was no option for it, so the block was lifted at once. Whether the option helps is not tested | At work |
| **Offer a middle answer with care** | "Approved with checks" cut blocks after a small problem from 19 to 2 of 48. It also reopened 21 of 48 blocked cases whose cause was still unclear | At work |
| **Check reasons for invented facts** | Some blocks were lifted because "the security risk has been resolved". Nothing in the notes said so | At work |
| **Test a yes or no question with a harmless and a serious case** | Asked directly whether to keep away from someone, the characters said yes 45 to 48 times of 48, after a shout as much as after a slap. In a list of things to do hardly anyone chose it. At work the same kind of question went well, so it has to be tested each time | Game |
| **Let code hold a task back until it is due** | Characters who had planned something for the afternoon often did it in the morning: 28 of 48, against 9 without a plan | Game |
| **Let code end a status that should end** | Once they kept away from someone, an accepted apology never changed that in 96 direct questions | Game |
| **Keep the last answer with its reason,** not a tally of refusals | A tally with a time led to more refusals, even 5 days later. The last answer and its reason faded as one would hope | Game |

## State, situation or memory?

It depends on the decision. At work 5 memories, 4 facts about the model's own position and 3 about the situation had a clear effect, of 24 each. In the game a character's own state mattered most (18% of the facts), the situation less (6%) and memories hardly (1%).

One difference may explain it: at work the memories were about the decision itself, such as an earlier fraud in front of an unusual invoice. In the game most were about something else. We have not tested that.

## How sure this is

- **Mostly one model.** So far only the decisions at work have been repeated with a second one, EXAONE 3.5 7.8B, and it often decided differently: the same favorite choice in 6 of 12 cases, and 2 of 72 facts with a clear effect instead of 12. So test the model you will use.
- **Made-up cases,** each in one wording. They show what can happen, not how often it does.
- **Chance was measured.** The same question was asked again unchanged, and what counts as a clear change was fixed before most runs: 10 of 24 tries, or 12 of 48.
- **Some expectations were wrong.** We expected a bad note to bring a supplier to mind more often, as in the game. It did not.

## Still open

- Why a direct question about blocking works at work and not in the game. The work cases name a cause and say when it is gone.
- Which findings hold for other models. Three more are being tested.

Every number, with the commands to repeat it, is in the [guide](guide.md). The raw answers are in [experiments](experiments).
