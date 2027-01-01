"""The wording a model reads about its choices. Switch sets by changing WORDING at the bottom."""

from actions import attempting, boredom, celebrating, defending, driven, exploring, food, healer, leisure, lost, market, medicine, money, potion, scarcity, searching, sleeping, grieving, strain, visiting, watching
from motivation.goals import GOALS, serves

RECOVERY = dict(rest=f"take an awake break for {sleeping.BREAK_MINUTES} minutes, restores a little energy without easing sleepiness or hunger",
                sleep=f"sleep for {sleeping.MINUTES // 60} hours, eases sleepiness, fatigue and pain, restores energy and health, does not ease hunger")

MEALS = dict(eat=f"eat for {food.EAT_MINUTES} minutes, uses {food.MEAL} portion and reduces hunger by {food.EAT_RELIEF}",
             gather=f"collect {food.HARVEST} portions of food in {food.GATHER_MINUTES} minutes and return to camp, tiring",
             mine="work in the old mine for 2 hours, pays 12 coins, very tiring",
             work=f"serve and clean for {money.WORK_MINUTES // 60} hours, pays {money.count(money.WAGE)}, tiring",
             dine=f"buy a meal and eat it for {food.EAT_MINUTES} minutes, costs {money.count(money.PRICE)} each and reduces hunger by {food.EAT_RELIEF}") | {
    market.FOOD: f"walk to the market and back in {market.TRIP_MINUTES} minutes with up to {market.CARRY[market.FOOD]} portions "
                 f"of food for camp, as many as you can pay for at {money.count(market.PRICES[market.FOOD])} each",
    market.BANDAGES: f"walk to the market and back in {market.TRIP_MINUTES} minutes with a roll of bandages you keep, costs "
                     f"{money.count(market.PRICES[market.BANDAGES])}, makes treating someone's wounds work much better",
    market.MEDICINE: f"walk to the market and back in {market.TRIP_MINUTES} minutes with a dose of medicine you keep, costs "
                     f"{money.count(market.PRICES[market.MEDICINE])}, only helps against illness, your own or that of someone you look after",
    market.POTION: f"walk to the market and back in {market.TRIP_MINUTES} minutes with a healing potion you keep, costs "
                   f"{money.count(market.PRICES[market.POTION])}, heals up to {potion.HEALS} health when you drink it",
    potion.KIND: f"uses up one and heals up to {potion.HEALS} health in {potion.MINUTES} minutes",
    medicine.KIND: f"take your own medicine and wait {medicine.MINUTES} minutes for it to work, uses one dose and speeds up recovery",
    healer.KIND: f"walk to the healer in town and back in {healer.MINUTES} minutes, costs {money.count(healer.PRICE)}. Treats wounds, pain and illness at once. "
                 "It usually helps much more than care at camp, but not always",
    searching.KIND: f"look there for whoever is missing for {searching.MINUTES} minutes and return to camp, tiring. Finds them if they are in that part of the forest or can be heard calling",
    watching.KIND: f"stay awake at camp for {watching.MINUTES // 60} hours and guard it, a thief who comes meanwhile is caught, slightly tiring",
    visiting.MEET: "listen to their stories for 30 minutes, good company",
    visiting.TRINKET: f"buy the traveler's only trinket for {money.count(visiting.PRICE)}, a gift to give to someone later",
    visiting.JOB: f"work there for {visiting.JOB_MINUTES // 60} hours, very tiring, pays each of you {money.count(visiting.SHARE)} if both stay to the end",
    celebrating.KIND: f"{celebrating.MINUTES // 60} hours of music, food and people in town and the walk back to camp, lifts the mood, free, slightly tiring",
    exploring.KIND: f"get to know that part of the deep forest in {exploring.MINUTES // 60} hours and return to camp, tiring",
    attempting.KIND: f"{{test}}, {attempting.MINUTES} minutes. It can fail, more easily when tired or unsure of yourself",
    leisure.FISH: f"sit at the river with a rod for 2 hours and return to camp, calming, brings home {leisure.CATCH} portion of food",
    leisure.SWIM: "swim in the pool below the waterfall for an hour and return to camp, lifts the mood, slightly tiring",
    leisure.DICE: "play for fun with the guests there for an hour, good company, lifts the mood, free",
    leisure.MUSIC: "sing and play by the campfire for an hour, lifts the mood and eases sadness and stress",
    defending.PREPARE: "put up stakes and ropes for 90 minutes, helps those who defend the camp but does nothing if nobody is there to fight, tiring",
    defending.DEFEND: "fight the attackers together with anyone else who does, you will probably get hurt. The more people fight, the better the chance to drive them off",
    defending.HIDE: f"stay out of sight for {defending.SLOT} minutes and then decide again, probably unhurt, but the others fight without you",
    defending.FLEE: "run away to safety, unhurt, but the others are left behind",
    lost.SHELTER: "rest under cover for 3 hours, eases tiredness and sleepiness",
    lost.FORAGE: f"look for berries and roots for {lost.FORAGING} minutes, reduces hunger by {lost.FOUND}, slightly tiring",
    lost.CALL: "shout for help for an hour, anyone searching any part of the forest meanwhile will find you",
    lost.HOME: "walk for 2 hours looking for the way back, very tiring. It may work, or lead you to another part of the forest"}

# The first version, kept as a backup. It nudges: it says what to weigh, whom to avoid and what is pointless.
ORIGINAL = MEALS | dict(
    **RECOVERY,
    study="read and learn for 2 hours, slightly tiring",
    train="hard physical practice for 2 hours, very tiring and it hurts",
    wait="stand around {place} for 10 minutes, which gains and recovers nothing",
    resent="You resent {name} and want to keep away from them.",
    decide="Decide for yourself what to do next, as this person would. Weigh what you want against your body, feelings, "
           "memories, and who is or may be at each place. Going somewhere means being around whoever is there.",
)

# Facts only. What to make of them is up to the model.
NEUTRAL = MEALS | dict(
    **RECOVERY,
    study="read and learn for 2 hours, slightly tiring",
    train="hard physical practice for 2 hours, tiring and leaves you sore",
    wait="do nothing {place} for 10 minutes, does not ease tiredness",
    resent="You resent {name}.",
    decide="Decide what to do next.",
)

# Help for someone who looks hurt, sick, hungry, tired or downcast, for both sets.
HELP = dict(
    tend="treat {whose} wounds for half an hour, eases pain and heals a little",
    nurse="look after {who} through their illness for half an hour, speeds up recovery a little",
    comfort="sit with {who} for half an hour, makes sad company a little easier to bear",
    feed=f"cook {{who}} a warm meal, half an hour at camp, uses {food.MEAL} portion, "
         f"reduces hunger by {food.FEED_RELIEF} and eases tiredness",
    buy=f"buy {{who}} a meal here for half an hour, costs the buyer {money.count(money.PRICE)} and reduces hunger by {food.EAT_RELIEF}",
)

# The same for both ways to get someone to the healer.
TREATED = (f"{healer.MINUTES/60:g} hours. The healer treats wounds, pain and illness at once, for {money.count(healer.PRICE)}, and usually helps much more "
           "than care at camp, but not always. Whoever is treated pays, or owes the one who helps if they cannot")
HELP |= dict(bring="take {who} to the healer in town and back, "+TREATED, fetch="go and fetch the healer to camp for {who}, "+TREATED)

WORDING = NEUTRAL


def wording(kind, a):
    """What an activity brings, as far as this NPC knows."""
    text = WORDING[kind]
    if goal := a.get("goal"):
        text = text.replace("{test}", GOALS[goal["key"]].test)
        if serves(goal, kind):
            text += ". Counts toward your goal" + (", but only half as much while you are very hungry" if kind in ("study", "train", "fish", "make music") and a["hunger"] >= food.DRAIN_FROM else "")
    text += driven.fact(a, kind) + boredom.fact(a, kind)
    if kind == "sleep" and grieving.heavy(a) and a["sleepiness"] < sleeping.NIGHT_FROM:
        text += ". You are hardly sleepy"
    text += strain.fact(a, kind, GOALS[a["goal"]["key"]].place if a.get("goal") else None)
    if (plan := a.get("plan")) and plan["kind"] == kind:
        text += f". You planned this for this {plan['text'].rsplit(' ', 1)[1]}"
    if kind in a.get("errands", ()):
        text += f". You told {' and '.join(a['errands'][kind])} you would bring them this"
    if kind == potion.KIND:
        text += (". You look unhurt, so it may heal nothing now" if a["health"] >= 100 and a.get("shaken") else
                 ". You are not hurt, so it would heal nothing now" if a["health"] >= 100 else f". Your health is {a['health']} of 100")
    if kind == "gather" and a.get("scarce"):
        text = text.replace(f"{food.HARVEST} portions", f"only {scarcity.HARVEST} portion")
    if kind == market.FOOD and a.get("dear"):
        text = text.replace(money.count(market.PRICES[kind]), money.count(scarcity.PRICE))
    if kind in ("eat", "dine") and a["hunger"] >= food.DRAIN_FROM:
        text += ", which stops it from costing you energy and good mood"
    if kind in ("eat", "dine") and not grieving.appetite(a):
        text += ". You have no appetite, so every bite would be an effort"
    if kind == "eat" and a.get("starved") and a["hunger"] < food.EAT_FROM:
        relief = a["hunger"] or "nothing"
        text = text.replace(f"by {food.EAT_RELIEF}", f"by {relief}")
        count = a.get("food")
        if count is not None:
            portions = f"{count} portion{'s' if count != 1 else ''}"
            text += f". Camp has {portions} left" if a.get("location") == "camp" else f". You last saw {portions} at camp"
        text += ". Others eat from the same store"
    if kind == "eat" and a.get("pacts") and a["hunger"] < scarcity.PACT_HUNGER:
        text += f". You agreed with {' and '.join(a['pacts'])} not to do this until you are very hungry"
    return text
