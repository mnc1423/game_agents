"""The market in town: prices, daily stock and what one trip brings back."""
import json

from . import food, money, scarcity, sickness, weather

PLACE = "town"
TRIP_MINUTES = 90
EFFORT = 8
OPENS = 6
CLOSES = 18
FOOD, BANDAGES, MEDICINE, POTION = "buy food", "buy bandages", "buy medicine", "buy potion"
GOODS = {FOOD: "food", BANDAGES: "bandages", MEDICINE: "medicine", POTION: "potions"}
PRICES = {FOOD: 2, BANDAGES: 5, MEDICINE: 6, POTION: 8}
STOCK = {FOOD: 8, BANDAGES: 2, MEDICINE: 2, POTION: 2}
CARRY = {FOOD: 5, BANDAGES: 1, MEDICINE: 1, POTION: 1}
# Of each thing they keep for themselves.
MOST = 3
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
SICK = 45
OWNED = 20
TOWN_COVERAGE = 30


def day(minute):
    """Market days start when it opens and is refilled."""
    return (minute - OPENS*60) // 1440


def short(db):
    return db.execute("SELECT 1 FROM meta WHERE key='shortage'").fetchone() is not None


def price(db, kind):
    return scarcity.PRICE if kind == FOOD and short(db) else PRICES[kind]


def stock(db, minute):
    row = db.execute("SELECT value FROM meta WHERE key='market'").fetchone()
    saved = json.loads(row[0]) if row else {}
    full = STOCK | ({FOOD: scarcity.STOCK} if short(db) else {})
    if saved.get("day") != day(minute):
        saved = {}
    left = full | saved.get("left", {})
    until = deliveries(db)
    if minute < until and saved.get("extra") != until:
        return {k: n+CARRY[k] for k, n in left.items()}
    if minute >= until and saved.get("extra"):
        return {k: max(0, n-CARRY[k]) for k, n in left.items()}
    return left


def deliveries(db):
    row = db.execute("SELECT value FROM meta WHERE key='deliveries'").fetchone()
    return int(row[0]) if row else 0


def sold_out(kind, minute):
    """The ID shared by everyone who knows that this has run out today."""
    return f"soldout:{kind}:{day(minute)}"


def purchase(db, profile, kind, minute):
    """Buy as much as they can carry, pay for and store. Return how much, and how much is left."""
    left = stock(db, minute)
    until = deliveries(db)
    room = food.CAPACITY-food.stock(db) if kind == FOOD else MOST-profile[GOODS[kind]]
    cost = price(db, kind)
    amount = max(0, min(CARRY[kind], profile["coins"]//cost, left[kind], room))
    left[kind] -= amount
    profile["coins"] -= amount*cost
    if kind == FOOD:
        food.store(db, amount)
    else:
        profile[GOODS[kind]] += amount
    db.execute("INSERT OR REPLACE INTO meta VALUES ('market',?)", (json.dumps(dict(day=day(minute), left=left, extra=until if minute < until else 0)),))
    return amount, left[kind]


def blocked(view, kind):
    a = view.attributes
    if why := weather.closed(view, PLACE):
        return why
    if why := sickness.weak(view):
        return why
    if not OPENS <= view.minute//60 % 24 < CLOSES:
        return f"the market is closed until {OPENS:02d}:00"
    if kind in a.get("sold out", ()):
        return f"the market has sold out of {GOODS[kind]} until tomorrow morning"
    if kind == FOOD and a.get("food") == food.CAPACITY:
        return "camp stores are full" if view.location == "camp" else "camp stores were full at last sight"
    if kind != FOOD and a.get(GOODS[kind], 0) >= MOST:
        return "you cannot carry any more"
    # They only know the higher price once they have seen it or been told.
    cost = scarcity.PRICE if kind == FOOD and a.get("dear") else PRICES[kind]
    if a.get("coins", 0) < cost:
        return f"it costs {money.count(cost)} and you have {a.get('coins', 0)}"
    if a["health"] < food.MIN_HEALTH or a["fatigue"] >= food.MAX_FATIGUE or a["energy"] < EFFORT:
        return "too tired or hurt to walk to town"
