"""Food rules and camp stores. Only people at camp can see the current stock."""
from . import scarcity

START = 6
CAPACITY = 20
SHORT = 3
MEAL = 1
PAIR = 2 * MEAL
EAT_MINUTES = 30
EAT_FROM = 25
EAT_RELIEF = 50
FEED_RELIEF = 60
VISIBLE = 60
DRAIN_FROM = 70
DRAIN = 2
MAX_HUNGER = 100
AWAKE_RATE = 5
SLEEP_RATE = 2.5
GATHER_MINUTES = 120
HARVEST = 3
EFFORT = 15
MIN_HEALTH = 20
MAX_FATIGUE = 70

# How strongly each factor influences a solo choice.
EAT_URGENCY = 2
SHORTAGE_WEIGHT = 12
EMPTY_HUNGER_WEIGHT = .65
HUNGER_WEIGHT = .12
DUTY_WEIGHT = .35
COMPASSION_WEIGHT = .3
ADVENTURE_WEIGHT = .2
TIRED_WEIGHT = .2
FOREST_COVERAGE = 24


def stock(db):
    return int(db.execute("SELECT value FROM meta WHERE key='food'").fetchone()[0])


def take(db, amount=MEAL):
    return db.execute("""UPDATE meta SET value=CAST(value AS INTEGER)-?
                         WHERE key='food' AND CAST(value AS INTEGER)>=?""", (amount, amount)).rowcount


def deposit(db, elapsed):
    short = db.execute("SELECT 1 FROM meta WHERE key='shortage'").fetchone()
    return store(db, (scarcity.HARVEST if short else HARVEST) * elapsed // GATHER_MINUTES)


def store(db, amount):
    amount = min(CAPACITY-stock(db), amount)
    db.execute("UPDATE meta SET value=value+? WHERE key='food'", (amount,))
    return amount


def hourly(db, name, node, asleep):
    # Keep the half point across interrupted sleeps without rounding each nap.
    rise = AWAKE_RATE
    if asleep:
        key = "half:"+name
        carried = db.execute("DELETE FROM meta WHERE key=?", (key,)).rowcount
        rise, remainder = divmod(int(2 * SLEEP_RATE) + carried, 2)
        if remainder:
            db.execute("INSERT INTO meta VALUES (?, ?)", (key, remainder))
    node["hunger"] = min(MAX_HUNGER, node["hunger"] + rise)
    if node["hunger"] == MAX_HUNGER:
        db.execute("DELETE FROM meta WHERE key=?", ("half:"+name,))
    if node["hunger"] >= DRAIN_FROM:
        for key in ("energy", "mood"):
            node[key] = max(0, node[key] - DRAIN)
