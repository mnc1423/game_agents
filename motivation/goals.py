"""What an NPC can work toward for days: the goals themselves, without any saved progress."""
from dataclasses import dataclass, field

from actions import market, weather

HOUR = 60
# Studying or training side by side brings both of them further.
TOGETHER = 1.5
# Practice beyond this in one day no longer sinks in, so these goals take days.
DAILY = 4 * HOUR
# Hours to make up after a failed test, and what each failed try teaches.
SETBACK = 4 * HOUR
LESSON = 10
# Without a model, a goal is given up after this long without progress.
STALLED = 5 * 1440
# How long before they think about a new one, and before an old one can come back.
PAUSE = 12 * HOUR
AGAIN = 14 * 1440


@dataclass(frozen=True)
class Goal:
    aim: str                    # "Your goal: ..."
    done: str                   # "Wizard ..."
    fits: tuple[str, ...]
    needs: str                  # How it is reached, for someone choosing a goal.
    measure: str                # study, train, fish, make music, food, explore, or what they must hold.
    amount: int = 0
    held: dict = field(default_factory=dict)
    test: str = ""              # What is left to do after the hours.
    place: str = ""


GOALS = {
    "spell": Goal("master a difficult spell", "mastered a difficult spell", ("Wizard",),
                  "12 hours of study, then casting it for real, which can fail", "study", 12*HOUR,
                  test="cast the difficult spell for real", place="library"),
    "record": Goal("break the record on the training course", "broke the record on the training course", ("Knight",),
                   "12 hours of training, then a run against the record, which can fail", "train", 12*HOUR,
                   test="run the course against the record", place="training ground"),
    "remedies": Goal("be ready for any illness or wound", "gathered supplies for any illness or wound", ("Cleric",),
                     "2 doses of medicine and 2 rolls of bandages in your own bag, from the market", "held",
                     held=dict(medicine=2, bandages=2)),
    "trails": Goal("know every part of the deep forest", "explored every part of the deep forest", ("Ranger",),
                   f"a trip to each of its {len(weather.PARTS)} parts, one a day: the " + ", the ".join(weather.PARTS), "explore", len(weather.PARTS)),
    "herbs": Goal("learn the book of remedies by heart", "learned the book of remedies by heart", ("Cleric", "Wizard"),
                  "8 hours of study, then reciting it without the book, which can fail", "study", 8*HOUR,
                  test="recite the book of remedies without looking", place="library"),
    "stone": Goal("lift the great stone", "lifted the great stone", ("Knight", "Ranger"),
                  "8 hours of training, then trying to lift it, which can fail", "train", 8*HOUR,
                  test="lift the great stone", place="training ground"),
    "pike": Goal("catch the old pike of the river", "caught the old pike of the river", ("Ranger", "Wizard", "Knight"),
                 "6 hours of fishing to learn its habits, then trying to land it, which can fail", "fish", 6*HOUR,
                 test="land the old pike", place="river"),
    "song": Goal("write a song about the party", "wrote a song about the party", ("Cleric", "Ranger", "Wizard"),
                 "5 hours of making music, then performing it at the campfire, which can fail", "make music", 5*HOUR,
                 test="perform the song about the party", place="camp"),
    "stores": Goal("bring 12 portions of food to camp", "brought 12 portions of food to camp", ("Cleric", "Knight", "Ranger"),
                   "food gathered in the forest, caught in the river or bought at the market", "food", 12),
    "savings": Goal("save up 40 coins", "saved up 40 coins", ("Wizard", "Knight", "Cleric", "Ranger"),
                    "coins earned with work and not spent", "held", held=dict(coins=40)),
}
SUPPLIES = {goods: kind for kind, goods in market.GOODS.items()}


def serves(goal, kind):
    """Whether an activity brings someone closer to the goal they have now, as described by simulation.goals.senses."""
    if goal["ready"] or goal["full"]:
        return False
    wanted = GOALS[goal["key"]]
    if wanted.measure == "food":
        return kind in ("gather", "fish", market.FOOD)
    if wanted.measure == "held":
        return any(goal["held"][item] < amount and kind in (("work", "mine", "repair bridge") if item == "coins" else (SUPPLIES[item],))
                   for item, amount in wanted.held.items())
    return kind == wanted.measure


def chance(a, tries):
    """How likely a test is to succeed, in percent. Rest, confidence and earlier tries help."""
    worn = max(a["fatigue"], a["sleepiness"], a["pain"], 100-a["energy"])
    return max(20, min(95, round(70 + .4*(a["confidence"]-50) - .4*worn + LESSON*tries)))
