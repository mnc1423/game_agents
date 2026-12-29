"""The market in town: prices, daily stock and what one trip brings back."""
import json

from . import food, money, weather

PLACE = "town"
TRIP_MINUTES = 90
EFFORT = 8
OPENS = 6
CLOSES = 18
FOOD, BANDAGES = "buy food", "buy bandages"
GOODS = {FOOD: "food", BANDAGES: "bandages"}
PRICES = {FOOD: 2, BANDAGES: 5}
STOCK = {FOOD: 8, BANDAGES: 2}
CARRY = {FOOD: 5, BANDAGES: 1}
MOST_BANDAGES = 3
# What a roll of bandages adds to having wounds treated.
DRESSING = dict(health=15, pain=-15)

# How strongly each factor influences a choice without a model.
SHORTAGE_WEIGHT = 11
SPARE_WEIGHT = 3
SPARE_FROM = 14
DUTY_WEIGHT = .25
COMPASSION_WEIGHT = .3
CAUTION_WEIGHT = .2
INJURED = 25
OWNED = 20


def day(minute):
    """Market days start when it opens and is refilled."""
    return (minute - OPENS*60) // 1440


def stock(db, minute):
    row = db.execute("SELECT value FROM meta WHERE key='market'").fetchone()
    saved = json.loads(row[0]) if row else {}
    return saved["left"] if saved.get("day") == day(minute) else dict(STOCK)


def sold_out(kind, minute):
    """The ID shared by everyone who knows that this has run out today."""
    return f"soldout:{kind}:{day(minute)}"


def purchase(db, profile, kind, minute):
    """Buy as much as they can carry, pay for and store. Return how much, and how much is left."""
    left = stock(db, minute)
    room = food.CAPACITY-food.stock(db) if kind == FOOD else MOST_BANDAGES-profile["bandages"]
    amount = max(0, min(CARRY[kind], profile["coins"]//PRICES[kind], left[kind], room))
    left[kind] -= amount
    profile["coins"] -= amount*PRICES[kind]
    if kind == FOOD:
        food.store(db, amount)
    else:
        profile["bandages"] += amount
    db.execute("INSERT OR REPLACE INTO meta VALUES ('market',?)", (json.dumps(dict(day=day(minute), left=left)),))
    return amount, left[kind]


def blocked(view, kind):
    a = view.attributes
    if why := weather.closed(view, PLACE):
        return why
    if not OPENS <= view.minute//60 % 24 < CLOSES:
        return f"the market is closed until {OPENS:02d}:00"
    if kind in a.get("sold out", ()):
        return f"the market has sold out of {GOODS[kind]} until tomorrow morning"
    if kind == FOOD and a.get("food") == food.CAPACITY:
        return "camp stores are full" if view.location == "camp" else "camp stores were full at last sight"
    if kind == BANDAGES and a.get("bandages", 0) >= MOST_BANDAGES:
        return "you cannot carry any more"
    if a.get("coins", 0) < PRICES[kind]:
        return f"it costs {money.count(PRICES[kind])} and you have {a.get('coins', 0)}"
    if a["health"] < food.MIN_HEALTH or a["fatigue"] >= food.MAX_FATIGUE or a["energy"] < EFFORT:
        return "too tired or hurt to walk to town until you rest"
