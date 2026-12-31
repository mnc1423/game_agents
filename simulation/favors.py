"""Errands and debts between two people. Only those two know of them, until one of them tells someone."""
from contextlib import contextmanager
import json

from actions import market, money, potion, sickness, weather
from motivation.goals import GOALS
from motivation.utility import regard
from .apologies import grievance, guilt, incidents
from .clock import Clock
from .events import Event
from .helping import occupied, refusals
from .memory import DAY, ago
from .perception import nearby, perspective, record

LOAN = 8
# Someone with this many coins has enough for a meal or a dose of medicine.
POOR = market.PRICES[market.MEDICINE]
MOST_DEBTS = 2
# Below this health they have a reason to want a healing potion.
HURT = 50
ERRAND_LASTS = 2 * DAY
DUE = 3 * DAY
LONGER = 2 * DAY
SOON = DAY
# A debt can come up again after this long.
AGAIN = 12 * 60
UNPAID = 10
GOODS = {"medicine": ("a dose of medicine", market.MEDICINE), "bandages": ("a roll of bandages", market.BANDAGES), "potions": ("a healing potion", market.POTION)}
# What someone can bring up, and the subject the other then has to answer.
MOVES = {"errand": "errand", "borrow": "loan", "delay": "delay", "remind": "debt"}
ACTS = ("deliver", "repay", "forgive", "atone")
# What someone can press on a person they have wronged, once a day: the price of a meal.
ATONES = money.PRICE


@contextmanager
def asking(db, wish):
    """While the other thinks about an answer, the save holds what was asked."""
    if wish:
        db.execute("INSERT OR REPLACE INTO meta VALUES ('asking',?)", (wish,))
    try:
        yield
    finally:
        if wish:
            db.execute("DELETE FROM meta WHERE key='asking'")


def every(db):
    row = db.execute("SELECT value FROM meta WHERE key='favors'").fetchone()
    return json.loads(row[0]) if row else []


def put(db, items):
    db.execute("INSERT OR REPLACE INTO meta VALUES ('favors',?)", (json.dumps(items),))


def add(db, **item):
    put(db, every(db) + [item])


def change(db, item, **values):
    put(db, [i | values if i == item else i for i in every(db)])


def close(db, item):
    put(db, [i for i in every(db) if i != item])


def debts(db, debtor=None, creditor=None):
    return [i for i in every(db) if i["kind"] == "debt" and debtor in (None, i["debtor"]) and creditor in (None, i["creditor"])]


def errands(db, buyer=None, asker=None):
    return [i for i in every(db) if i["kind"] == "errand" and buyer in (None, i["buyer"]) and asker in (None, i["asker"])]


def profile(db, name):
    return json.loads(db.execute("SELECT profile FROM characters WHERE name=?", (name,)).fetchone()[0])


def shift(db, name, key, delta):
    db.execute("""UPDATE characters SET profile=json_set(profile,'$.'||?,json_extract(profile,'$.'||?)+?) WHERE name=?""", (key, key, delta, name))


def warm(db, source, target, **deltas):
    for key, delta in deltas.items():
        db.execute("""UPDATE relations SET bond=json_set(bond,'$.'||?,max(0,min(100,json_extract(bond,'$.'||?)+?)))
                      WHERE source=? AND target=?""", (key, key, delta, source, target))


def note(db, minute, actor, other, text):
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)",
               (actor, other, f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d} · {text}"))


def remember(db, kind, subject, other, minute, place, key=""):
    """Both sides keep it, even if one of them is asleep or elsewhere when it comes to pass."""
    from .memory import KINDS
    fact = KINDS[kind][2].format(a=subject, b=other)
    for name in (subject, other):
        db.execute("""INSERT INTO observations(observer,event_id,minute,source,kind,subject,other,place,fact)
                      VALUES (?,?,?,'self',?,?,?,?,?) ON CONFLICT DO NOTHING""",
                   (name, f"{kind}:{subject}:{other}:{minute}{key}", minute, kind, subject, other, place, fact))


def owe(db, debtor, creditor, amount, minute, why):
    add(db, kind="debt", debtor=debtor, creditor=creditor, amount=amount, made=minute, due=minute+DUE, why=why, late=False, talked=None, longer=0)


def wants(db, actor):
    """What someone has a reason to ask for: medicine when ill, a potion when badly hurt or afraid, and supplies for a goal."""
    a = profile(db, actor)
    needed = {"medicine": 1} if a["illness"] >= sickness.VISIBLE else {}
    if a["health"] < HURT or a["fear"] >= potion.FEAR_FROM:
        needed["potions"] = 1
    row = db.execute("SELECT value FROM meta WHERE key=?", ("goal:"+actor,)).fetchone()
    goal = json.loads(row[0]).get("key") if row else None
    for item, amount in (GOALS[goal].held.items() if goal else ()):
        if item in GOODS:
            needed[item] = max(amount, needed.get(item, 0))
    return [item for item, amount in needed.items() if a.get(item, 0) < amount and not any(e["item"] == item for e in errands(db, asker=actor))]


def around(db, actor):
    """People here who are awake and free to deal with."""
    busy = occupied(db)
    place = profile(db, actor)["location"]
    return [] if actor in busy else [n for n in nearby(db, place) if n != actor and n not in busy]


def moves(db, speaker, listener, minute):
    """What one can bring up with the other now."""
    found = []
    if listener not in refusals(db, speaker, minute, "denied"):
        found += ["errand:"+item for item in wants(db, speaker)]
        if profile(db, speaker)["coins"] < POOR and len(debts(db, debtor=speaker)) < MOST_DEBTS and not debts(db, speaker, listener) and not debts(db, listener, speaker):
            found.append("borrow:coins")
    if (debt := pressing(db, speaker, listener, minute)) and debt["longer"] < 2:
        found.append("delay:debt")
    if (debt := pressing(db, listener, speaker, minute)) and debt["late"]:
        found.append("remind:debt")
    return found


def pressing(db, debtor, creditor, minute):
    """The oldest debt that is due within a day and has not been discussed lately."""
    return next((d for d in debts(db, debtor, creditor) if d["due"]-minute <= DAY and (d["talked"] is None or minute-d["talked"] >= AGAIN)), None)


def replies(db, speaker, listener, asked, minute):
    coins = profile(db, speaker)["coins"]
    if asked == "errand":
        return ["accept:errand", "refuse:errand"]
    if asked == "loan":
        return ["accept:loan", "give:loan"] * (coins >= LOAN) + ["refuse:loan"]
    if asked == "delay":
        return ["accept:delay", "forgive:delay", "refuse:delay"]
    return ["pay:debt"] * (coins >= pressing(db, speaker, listener, minute)["amount"]) + ["soon:debt", "refuse:debt"]


def acts(db, actor):
    """What can be handed over, paid or let go without a conversation, by person."""
    found, mine, minute = {}, profile(db, actor), Clock(db).minute
    for other in around(db, actor):
        for errand in errands(db, actor, other):
            if mine[errand["item"]]:
                found[f"deliver:{errand['item']}@{other}"] = f"give {other} {GOODS[errand['item']][0]} as you agreed. They will owe you {money.count(price(errand['item']))}"
        for debt in debts(db, actor, other)[:1]:
            if mine["coins"] >= debt["amount"]:
                found["repay@"+other] = f"pay {other} back the {money.count(debt['amount'])} you owe"
        for debt in debts(db, creditor=actor, debtor=other)[:1]:
            if debt["late"]:
                found["forgive@"+other] = f"tell {other} that they need not pay back the {money.count(debt['amount'])}"
        if can_atone(db, actor, other, mine["coins"], minute):
            found["atone@"+other] = (f"give {other} {money.count(ATONES)} to keep, after what you did to them. You would have {mine['coins']-ATONES} left. "
                                     f"A meal at the inn costs {money.PRICE}")
    return found


def can_atone(db, actor, other, coins, minute):
    """Only for a wrong that is still unsettled between them."""
    return coins >= ATONES and bool(incidents(db, actor, other, minute)) and not db.execute(
        "SELECT 1 FROM observations WHERE observer=? AND kind='gave' AND subject=? AND other=? AND minute>?", (actor, other, actor, minute-DAY)).fetchone()


def price(item):
    return market.PRICES[GOODS[item][1]]


def act(db, actor, other, verb, item, minute, place):
    """Carry out one of the above. Return what they did, in words."""
    if verb == "deliver":
        errand = next(e for e in errands(db, actor, other) if e["item"] == item)
        shift(db, actor, item, -1)
        shift(db, other, item, 1)
        close(db, errand)
        owe(db, other, actor, price(item), minute, GOODS[item][0])
        remember(db, "errand", other, actor, minute, place)
        warm(db, other, actor, trust=4, friendship=3)
        return f"give {other} {GOODS[item][0]} as agreed"
    if verb == "atone":
        shift(db, actor, "coins", -ATONES)
        shift(db, other, "coins", ATONES)
        remember(db, "gave", other, actor, minute, place)
        warm(db, other, actor, trust=2, friendship=2)
        return f"give {other} {money.count(ATONES)} to keep"
    if verb == "repay":
        return pay(db, debts(db, actor, other)[0], minute, place)
    return let_go(db, debts(db, other, actor)[0], minute, place)


def pay(db, debt, minute, place):
    debtor, creditor = debt["debtor"], debt["creditor"]
    shift(db, debtor, "coins", -debt["amount"])
    shift(db, creditor, "coins", debt["amount"])
    close(db, debt)
    remember(db, "repaid", creditor, debtor, minute, place)
    warm(db, creditor, debtor, trust=2 if debt["late"] else 4)
    return f"pay {creditor} back {money.count(debt['amount'])}"


def let_go(db, debt, minute, place):
    close(db, debt)
    remember(db, "forgave", debt["debtor"], debt["creditor"], minute, place)
    warm(db, debt["debtor"], debt["creditor"], trust=3, friendship=4)
    return f"let {debt['debtor']} off a debt of {money.count(debt['amount'])}"


def overdue(db, debt, minute, place):
    if debt["late"]:
        return
    change(db, debt, late=True)
    remember(db, "unpaid", debt["debtor"], debt["creditor"], minute, place)
    grievance(db, debt["creditor"], debt["debtor"], UNPAID)
    warm(db, debt["creditor"], debt["debtor"], trust=-6)
    note(db, minute, debt["debtor"], debt["creditor"], f"{debt['debtor']} did not pay {debt['creditor']} back in time")


def settle(db, choice, reply, asker, other, minute, place, key):
    """Apply what came of a request. Return what each will remember of it, as (asker, other)."""
    verb, item = choice.split(":")
    answer = reply.split(":")[0]
    if verb == "errand":
        what = GOODS[item][0]
        if answer == "accept":
            add(db, kind="errand", buyer=other, asker=asker, item=item, made=minute)
            note(db, minute, other, asker, f"{other} agreed to buy {what} for {asker}")
            return f"{other} agreed to buy you {what}.", f"You agreed to buy {asker} {what}."
        record(db, Event(key+":ask", minute, "denied", asker, place, other))
        return f"{other} would not buy you {what}.", f"You would not buy {asker} {what}."
    if verb == "borrow":
        if answer == "refuse":
            record(db, Event(key+":ask", minute, "denied", asker, place, other))
            return f"{other} would not lend you coins.", f"You would not lend {asker} coins."
        shift(db, other, "coins", -LOAN)
        shift(db, asker, "coins", LOAN)
        coins = money.count(LOAN)
        if answer == "give":
            remember(db, "gave", asker, other, minute, place)
            warm(db, asker, other, trust=4, friendship=5)
            note(db, minute, other, asker, f"{other} gave {asker} {coins}")
            return f"{other} gave you {coins} to keep.", f"You gave {asker} {coins} to keep."
        owe(db, asker, other, LOAN, minute, "a loan")
        remember(db, "lent", asker, other, minute, place)
        warm(db, asker, other, trust=3, friendship=2)
        note(db, minute, other, asker, f"{other} lent {asker} {coins}")
        return f"{other} lent you {coins}.", f"You lent {asker} {coins}."
    debtor, creditor = (asker, other) if verb == "delay" else (other, asker)
    debt = pressing(db, debtor, creditor, minute)
    said = debt | dict(talked=minute)
    change(db, debt, talked=minute)
    if answer in ("accept", "soon"):
        change(db, said, due=max(minute, debt["due"]) + (LONGER if verb == "delay" else SOON), longer=debt["longer"]+1)
        texts = f"{debtor} has more time to pay {creditor} back.", None
    elif answer == "forgive":
        note(db, minute, creditor, debtor, f"{creditor} {let_go(db, said, minute, place)}")
        texts = f"{creditor} let {debtor} off the debt.", None
    elif answer == "pay":
        pay(db, said, minute, place)
        note(db, minute, debtor, creditor, f"{debtor} paid {creditor} back {money.count(debt['amount'])}")
        texts = f"{debtor} paid {creditor} back.", None
    elif verb == "delay":
        texts = f"{creditor} would not give {debtor} more time.", None
    else:
        overdue(db, said, minute, place)
        warm(db, creditor, debtor, trust=-6)
        texts = f"{debtor} would not pay {creditor} back.", None
    return texts[0], texts[0]


def hourly(db, minute):
    """Debts fall due and errands run out. Neither disappears without someone remembering it."""
    for debt in debts(db):
        if minute >= debt["due"]:
            overdue(db, debt, minute, "camp")
    if weather.now(db).get("phase") == "storm":
        return
    for errand in errands(db):
        if minute-errand["made"] >= ERRAND_LASTS:
            close(db, errand)
            # Nobody minds once they have it from somewhere else.
            if errand["item"] in wants(db, errand["asker"]):
                remember(db, "forgot", errand["asker"], errand["buyer"], minute, "camp")
                warm(db, errand["asker"], errand["buyer"], trust=-6)
                note(db, minute, errand["buyer"], errand["asker"], f"{errand['buyer']} never bought {GOODS[errand['item']][0]} for {errand['asker']}")


def promised(db, actor, a):
    """What they still have to buy for others, by market trip: the people waiting for it."""
    found = {}
    for errand in errands(db, buyer=actor):
        found.setdefault(errand["item"], []).append(errand["asker"])
    return {GOODS[item][1]: people for item, people in found.items() if a[item] < len(people)}


def when(debt, minute):
    left = debt["due"]-minute
    return f"It was due {ago(-left)}." if left < 0 else "It is due now." if left == 0 else "It is due in " + ago(left).replace(" ago", "").replace("just now", "a few minutes") + "."


def described(db, actor, minute):
    lines = []
    for item in every(db):
        if item["kind"] == "errand" and actor in (item["buyer"], item["asker"]):
            what, coins, since = GOODS[item["item"]][0], money.count(price(item["item"])), ago(minute-item["made"])
            lines.append(f"You told {item['asker']} {since} that you would buy them {what} in town. They will owe you {coins} for it." if actor == item["buyer"] else
                         f"{item['buyer']} told you {since} that they would buy you {what} in town. You will owe them {coins} for it.")
        elif item["kind"] == "debt" and actor in (item["debtor"], item["creditor"]):
            coins = f"{money.count(item['amount'])} for {item['why']}"
            lines.append((f"You owe {item['creditor']} {coins}. " if actor == item["debtor"] else f"{item['debtor']} owes you {coins}. ") + when(item, minute))
    return lines


def words(db, speaker, other, choice, minute):
    """One choice in plain words, with what it costs."""
    verb, _, item = choice.partition(":")
    if verb == "errand":
        return f"ask {other} to buy you {GOODS[item][0]} on a trip to town. You would owe them {money.count(price(item))}" + (
            f". It helps you recover as much as {sickness.MEDICINE//sickness.ASLEEP} hours of sleep" if item == "medicine" and profile(db, speaker)["illness"] else
            f". It heals up to {potion.HEALS} health" if item == "potions" else "") + (
            ". You cannot go to town for it yourself now" if market.blocked(perspective(db, speaker), GOODS[item][1]) else "")
    if verb == "borrow":
        return (f"ask {other} to lend you {money.count(LOAN)}, to pay back within {DUE//DAY} days. A meal at the inn costs {money.PRICE} and eases hunger. "
                f"A dose of medicine costs {price('medicine')} and only helps against illness")
    if item == "errand":
        errand = {"accept": "say yes. You pay at the market, they owe you the price, and you give it to them when you next meet", "refuse": "say no"}
        return errand[verb]
    if item == "loan":
        coins = money.count(LOAN)
        return dict(accept=f"lend {other} {coins}, to be paid back within {DUE//DAY} days", give=f"give {other} {coins} to keep", refuse=f"do not give {other} any coins")[verb]
    debt = pressing(db, speaker, other, minute) or pressing(db, other, speaker, minute)
    coins = money.count(debt["amount"])
    return {"delay:debt": f"ask {other} for more time to pay back the {coins} you owe", "remind:debt": f"ask {other} to pay back the {coins} they owe you",
            "accept:delay": f"give {other} {LONGER//DAY} more days to pay back the {coins}", "forgive:delay": f"tell {other} that they need not pay back the {coins}",
            "refuse:delay": "do not give them more time", "pay:debt": f"pay {other} the {coins} now",
            "soon:debt": f"say you will pay the {coins} within a day", "refuse:debt": f"say you will not pay the {coins}"}[choice]


def request(db, actor, other):
    """What the other has just asked for and what it would mean, as plain facts."""
    row = db.execute("SELECT value FROM meta WHERE key='asking'").fetchone()
    verb, _, item = row[0].partition(":") if row else ("", "", "")
    if verb == "errand":
        text = (f"{other} asks you to buy them {GOODS[item][0]} on a trip to town. You need not go now, only within {ERRAND_LASTS//DAY} days. "
                f"A trip takes {market.TRIP_MINUTES} minutes and you can buy other things on it. You pay {money.count(price(item))} and {other} then owes you the same.")
        return text + (f" {other} is too sick to walk to town." if profile(db, other)["illness"] >= sickness.WEAK else "")
    if verb == "borrow":
        coins = profile(db, actor)["coins"]
        return f"{other} asks to borrow {money.count(LOAN)} for {DUE//DAY} days." + (f" You would have {coins-LOAN} left until then." if coins >= LOAN else "")
    return ""


def ours(choices):
    """Whether these are answers to something from this module."""
    return any(c.endswith((":errand", ":loan", ":delay")) or c in ("soon:debt", "refuse:debt") for c in choices)


# Without a model.

def scores(db, view):
    """Reasons to ask, hand over, pay or let go, as (choice, parts)."""
    a, minute = view.attributes, view.minute
    for choice in acts(db, view.actor):
        verb, other = choice.split("@")
        bond = regard(view.relationships[other])
        if verb == "repay":
            debt = debts(db, view.actor, other)[0]
            # Paying back early must not leave them with nothing again.
            spare = 0 if debt["due"]-minute <= DAY or a["coins"]-debt["amount"] >= 2*POOR else -80
        yield choice, (dict(promise=70, duty=.3*a["duty"]) if verb.startswith("deliver") else
                       dict(owed=45, duty=.4*a["duty"], spare=spare) if verb == "repay" else
                       dict(guilt=guilt(a, incidents(db, view.actor, other, minute), minute), wealth=-.2*a["wealth"]) if verb == "atone" else
                       dict(care=.5*a["compassion"], company=.3*bond, wealth=-.3*a["wealth"]))
    for other in around(db, view.actor):
        bond = view.relationships[other]
        for move in moves(db, view.actor, other, minute):
            verb, _, item = move.partition(":")
            if verb == "errand":
                ill = item == "medicine" and a["illness"] >= sickness.VISIBLE
                hurt = 20 + .5*(100-a["health"]) + .3*a["fear"]
                able = not market.blocked(view, GOODS[item][1])
                yield f"{move}@{other}", dict(need=20 + .7*a["illness"] if ill else hurt if item == "potions" else 15, trust=.4*bond["trust"], pride=-.4*a["pride"], able=-40 if able else 0)
            elif verb == "borrow":
                need = 25 + .5*a["hunger"] + .3*a["illness"]
                yield f"{move}@{other}", dict(need=need, trust=.4*bond["trust"], pride=-.5*a["pride"], alternative=-20)
            elif verb == "delay":
                yield f"{move}@{other}", dict(owed=20, duty=.4*a["duty"], short=30 if a["coins"] < pressing(db, view.actor, other, minute)["amount"] else -60)
            else:
                yield f"{move}@{other}", dict(owed=40, wealth=.3*a["wealth"], pride=.2*a["pride"])


def reason(choice, other):
    return dict(errand=f"{other} could get it for me.", borrow="I am out of coins.", delay="I cannot pay yet.", remind=f"{other} still owes me.",
                deliver=f"I promised {other}.", repay=f"I owe {other}.", forgive=f"{other} needs the coins more than I do.",
                atone=f"I keep thinking of what I did to {other}.")[choice.partition(":")[0]]


def answer(view, other, choices, roll):
    """How someone answers without a model, and why."""
    a, bond = view.attributes, regard(view.relationships[other])
    if "accept:errand" in choices:
        yes = a["compassion"] + a["duty"] + .4*bond - .4*max(a["fatigue"], a["illness"]) + min(0, a["coins"]-POOR)*5 >= 25 + roll%31
        return ("accept:errand", "I can bring it along.") if yes else ("refuse:errand", "I have enough to do.")
    if "refuse:loan" in choices:
        kind = a["compassion"] + .5*bond + (a["coins"]-LOAN) - .3*a["wealth"]
        if "accept:loan" not in choices or kind < 15 + roll%26:
            return "refuse:loan", "I need my coins."
        return ("give:loan", "They need it more than I do.") if kind >= 90 + roll%21 else ("accept:loan", "I will get it back.")
    if "accept:delay" in choices:
        kind = a["compassion"] + .5*bond
        return ("forgive:delay", "It is only a few coins.") if kind >= 75 + roll%31 else ("accept:delay", "A little longer, then.") if kind >= 5 + roll%31 else (
            "refuse:delay", "A debt is a debt.")
    if "pay:debt" in choices and a["duty"] + .3*bond >= roll%21:
        return "pay:debt", "They are right. I owe it."
    return ("soon:debt", "I will manage somehow.") if a["duty"] + .5*bond >= roll%31 else ("refuse:debt", "They can wait forever.")


VOICE = {
    "Wizard": dict(errand="I need {} from town. Could you bring it? I shall pay you back.", borrow="I find myself short. Could you lend me a few coins?",
                   delay="I cannot pay you yet. A little more time?", remind="There is the matter of the coins you owe me.",
                   accept="Very well.", give="Keep it. I have no use for it.", refuse="I must decline.", forgive="Forget the debt. It is trifling.", pay="Quite right. Here.", soon="You shall have it tomorrow."),
    "Knight": dict(errand="I need {} from town. Bring me some? I'll pay you back!", borrow="I'm broke. Lend me a few coins?",
                   delay="I don't have your coins yet. Give me some time!", remind="You still owe me. Pay up!",
                   accept="Done!", give="Take it. No need to pay me back!", refuse="No. Not this time.", forgive="Forget it. We're even!", pay="Here! I pay my debts!", soon="Tomorrow! My word on it!"),
    "Cleric": dict(errand="Could you bring me {} from town, dear? I'll pay you back.", borrow="I'm a little short, dear. Could you lend me a few coins?",
                   delay="I'm sorry, I can't pay you back yet. May I have more time?", remind="I hate to ask, but could you pay me back?",
                   accept="Of course, dear.", give="Please, keep it.", refuse="I'm sorry, I can't.", forgive="Don't worry about it any more.", pay="Of course. Thank you for waiting.", soon="Tomorrow, I promise."),
    "Ranger": dict(errand="Hey, grab me {} in town? I'll pay you back!", borrow="My purse is empty! Spare a few coins?",
                   delay="About those coins... a bit more time?", remind="Hey! Where are my coins?",
                   accept="Sure thing!", give="All yours! Keep it!", refuse="Nope, sorry!", forgive="Ah, forget about it!", pay="Oh, right! Here!", soon="Tomorrow! Promise!"),
}


def say(speaker, choice):
    verb, _, item = choice.partition(":")
    return VOICE[speaker][verb].format(GOODS[item][0] if item in GOODS else "")
