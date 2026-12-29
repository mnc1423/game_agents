"""Coins, wages and the price of a meal. Only the owner knows how many coins they have."""
START = 10
PRICE = 4
WAGE = 8
WORK_MINUTES = 120
EFFORT = 12
PLACE = "inn"

# How strongly each factor influences a choice without a model.
SAVINGS = 24
NEED_WEIGHT = 2
DUTY_WEIGHT = .3
WEALTH_WEIGHT = .2
TIRED_WEIGHT = .3
THRIFT = 24
COMFORT_WEIGHT = .1
SPARE_STORES = 10
# Leaving camp to buy a meal while there is food in front of them.
WALK_COST = 20


def earned(elapsed):
    return WAGE * elapsed // WORK_MINUTES


def pay(db, name, amount=PRICE):
    """Take the coins if they are there. True if paid."""
    return db.execute("""UPDATE characters SET profile=json_set(profile,'$.coins',json_extract(profile,'$.coins')-?)
                         WHERE name=? AND json_extract(profile,'$.coins')>=?""", (amount, name, amount)).rowcount


def count(coins):
    return f"{coins} coin{'s' * (coins != 1)}"
