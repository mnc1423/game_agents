"""The wording a model reads about its choices. Switch sets by changing WORDING at the bottom."""

from actions import food

MEALS = dict(eat=f"eat for {food.EAT_MINUTES} minutes, uses {food.MEAL} portion and reduces hunger by {food.EAT_RELIEF}",
             gather=f"collect {food.HARVEST} portions of food in {food.GATHER_MINUTES} minutes and return to camp, tiring")

# The first version, kept as a backup. It nudges: it says what to weigh, whom to avoid and what is pointless.
ORIGINAL = dict(
    **MEALS,
    rest="sleep for 4 hours, the only way to recover from tiredness",
    study="read and learn for 2 hours, slightly tiring",
    train="hard physical practice for 2 hours, very tiring and it hurts",
    wait="stand around {place} for half an hour, which gains and recovers nothing",
    resent="You resent {name} and want to keep away from them.",
    decide="Decide for yourself what to do next, as this person would. Weigh what you want against your body, feelings, "
           "memories, and who is or may be at each place. Going somewhere means being around whoever is there.",
)

# Facts only. What to make of them is up to the model.
NEUTRAL = dict(
    **MEALS,
    rest="sleep for 4 hours, eases tiredness and pain and heals wounds",
    study="read and learn for 2 hours, slightly tiring",
    train="hard physical practice for 2 hours, tiring and leaves you sore",
    wait="do nothing {place} for half an hour, does not ease tiredness",
    resent="You resent {name}.",
    decide="Decide what to do next.",
)

# Help for someone who looks hurt, hungry or tired, for both sets.
HELP = dict(
    tend="treat {whose} wounds for half an hour, eases pain and heals a little",
    feed=f"cook {{who}} a warm meal, half an hour at camp, uses {food.MEAL} portion, "
         f"reduces hunger by {food.FEED_RELIEF} and eases tiredness",
)

WORDING = NEUTRAL
