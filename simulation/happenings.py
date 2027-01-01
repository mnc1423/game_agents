"""Things that happen to the whole camp. They wait in the event queue like activities do, under the name "world"."""
import hashlib
import json

import world
from actions import celebrating, defending, food, lost, market, scarcity, searching, sickness, visiting, watching, weather
from . import absence, attack, celebrations, fear, letters, quests, reviews, shortage, theft, visitors
from .clock import Clock, PHYSICAL_INTERVAL
from .consequences import current, finish, wait
from .events import Event, Observation
from .helping import occupied, profile
from .perception import asleep, move, notice, perspective, record, save

WORLD = "world"
DAWN = 6 * 60
# With random events on, one day in this many brings each of these.
STORMS = 7
ILLNESSES = 10
LOST = 12
SHORTAGES = 12
THEFTS = 14
ATTACKS = 20
GUESTS = 8
QUESTS = 9
TIDINGS = 15
# One chance per hour while someone is lost.
REPORT = 36
# How often a thief checks an occupied camp, how long they bother, and the chance that someone outdoors sees them run.
PROWL = 30
PATIENCE = 2 * 1440
SEEN = 3


def roll(db, *key):
    """The same save always gets the same luck."""
    seed, = db.execute("SELECT value FROM meta WHERE key='seed'").fetchone()
    return int(hashlib.sha256(json.dumps([seed, WORLD, *key]).encode()).hexdigest(), 16)


def random_events(db):
    return db.execute("SELECT 1 FROM meta WHERE key='events' AND value='1'").fetchone() is not None


def set_random(db, on):
    db.execute("INSERT OR REPLACE INTO meta VALUES ('events',?)", (str(int(on)),))
    if not on:
        db.execute("UPDATE events SET done=1 WHERE actor=? AND kind IN ('clouds','sick','lost','spoil','prowl','tracks','guest','offer','report','reference','fair','post','notice') AND done=0", (WORLD,))


def queue(db, kind, minute):
    Clock(db).queue.schedule(Event(f"{kind}:{minute}", minute, kind, WORLD, "camp"))


def daily(db, minute):
    """Plan events at dawn. During a search a passer-by can arrive any hour."""
    if not random_events(db):
        return
    if absence.missing(db):
        if roll(db, "report", minute) % REPORT == 0:
            queue(db, "report", minute+1)
        return
    if minute % 1440 != DAWN:
        return
    if not weather.now(db) and roll(db, "storm", minute) % STORMS == 0:
        queue(db, "clouds", minute + 1 + roll(db, "hour", minute) % (12*60))
    if not anyone_sick(db) and roll(db, "illness", minute) % ILLNESSES == 0:
        queue(db, "sick", minute + 1 + roll(db, "onset", minute) % (12*60))
    if roll(db, "lost", minute) % LOST == 0:
        queue(db, "lost", minute + 1 + roll(db, "walk", minute) % (10*60))
    if not shortage.now(db) and roll(db, "shortage", minute) % SHORTAGES == 0:
        queue(db, "spoil", minute + 1 + roll(db, "spoiling", minute) % (12*60))
    if not (about(db)) and roll(db, "theft", minute) % THEFTS == 0:
        queue(db, "prowl", minute + 1 + roll(db, "prowl", minute) % (16*60))
    if not attack.now(db) and roll(db, "attack", minute) % ATTACKS == 0:
        queue(db, "tracks", minute + 1 + roll(db, "approach", minute) % (14*60))
    if roll(db, "guest", minute) % GUESTS == 0:
        kind = "guest" if roll(db, "which", minute) % 2 else "offer"
        queue(db, kind, minute + 1 + roll(db, "arrival", minute) % (12*60))
    if not quests.get(db) and roll(db, "quests", minute) % QUESTS == 0:
        queue(db, "notice", minute + 1 + roll(db, "notice", minute) % (12*60))
    if roll(db, "reference", minute) % 7 == 0:
        queue(db, "reference", minute + 240)
    if roll(db, "tidings", minute) % TIDINGS == 0:
        queue(db, "fair" if roll(db, "tiding", minute) % 2 else "post", minute + 1 + roll(db, "messenger", minute) % (12*60))


def announce(db, minute):
    start = celebrating.first_evening(minute)
    visitors.put(db, "festival", dict(start=start))
    queue(db, "opens", start)
    # A little after the end, so that whoever stays to the last minute has been there.
    queue(db, "closes", start + celebrating.LASTS + 10)
    journal(db, minute, f"The town announced a festival for the evening of day {start//1440+1}.")
    for name in people(db):
        celebrations.notice(db, name, minute)


def bad_news(db, minute):
    """A letter reaches someone who is awake. False if nobody is, or someone already grieves."""
    able = [n for n in people(db) if not asleep(db, n) and profile(db, n)["location"] != lost.PLACE]
    if not able or grieving_now(db):
        return False
    name = able[roll(db, "letter", minute) % len(able)]
    letters.deliver(db, name, minute, roll(db, "news", minute))
    journal(db, minute, f"{name} got a letter with bad news from home. Nobody else knows.")
    return True


def quarrel(db, minute):
    """An argument between two people in the same place ends with a slap. Whoever else is there sees it."""
    free = [n for n in people(db) if n not in occupied(db) and profile(db, n)["location"] != lost.PLACE]
    pairs = [(a, b) for a in free for b in free if a != b and profile(db, a)["location"] == profile(db, b)["location"]]
    if not pairs:
        return False
    victim, other = pairs[roll(db, "quarrel", minute) % len(pairs)]
    world.apply_change(db, world.load(db), dict(actor=victim, target=other, kind="struck"))
    journal(db, minute, f"{victim} and {other} argued, and {other} slapped {victim}.")
    reviews.schedule(db, victim, "resent", other, f"{other} just slapped you.")
    return True


def grieving_now(db):
    return any(profile(db, name).get("grief") for name in people(db))


def trigger(db, kind, mind=None):
    """Start something now, at the player's request."""
    if kind == "report":
        from . import recall
        return recall.report(db, Clock(db).minute, mind, manual=True)
    if kind == "reference":
        from . import references
        return references.ask(db, Clock(db).minute, mind, manual=True)
    if kind == "sickness":
        if anyone_sick(db):
            raise ValueError("Someone is already sick.")
        if not sick(db, Clock(db).minute):
            raise ValueError("Everyone has just recovered and cannot fall ill again yet.")
        return
    if kind == "missing":
        if absence.missing(db):
            raise ValueError("Someone is already missing.")
        if weather.now(db).get("phase") == "storm":
            raise ValueError("The forest is closed until the storm passes.")
        if not lose(db, Clock(db).minute):
            raise ValueError("Everyone is asleep, busy helping someone, sick or badly hurt.")
        return
    if kind == "shortage":
        if shortage.now(db):
            raise ValueError("Food is already short.")
        spoil(db, Clock(db).minute)
        return
    if kind in ("visitor", "job"):
        if visitors.get(db, "traveler" if kind == "visitor" else "job"):
            raise ValueError("A traveler is already at the inn." if kind == "visitor" else "A job is already on offer.")
        (arrive if kind == "visitor" else post)(db, Clock(db).minute)
        return
    if kind == "quest":
        if quests.get(db):
            raise ValueError("There already is a quest.")
        if quests.post(db, Clock(db).minute) is False:
            raise ValueError("No story is ready for a notice yet.")
        return
    if kind == "festival":
        if visitors.get(db, "festival"):
            raise ValueError("A festival is already planned.")
        announce(db, Clock(db).minute)
        return
    if kind == "letter":
        if grieving_now(db):
            raise ValueError("Someone is already grieving.")
        if not bad_news(db, Clock(db).minute):
            raise ValueError("Nobody is awake to get a letter.")
        return
    if kind == "quarrel":
        if not quarrel(db, Clock(db).minute):
            raise ValueError("Nobody is awake and free in the same place as someone else.")
        return
    if kind == "attack":
        if attack.now(db):
            raise ValueError("An attack is already on its way.")
        approach(db, Clock(db).minute)
        return
    if kind == "theft":
        if about(db):
            raise ValueError("A thief is already about, or the last theft is still fresh.")
        prowl(db, Clock(db).minute)
        return
    if kind != "storm":
        raise ValueError("Unknown event.")
    if weather.now(db):
        raise ValueError("A storm is already here or on its way.")
    db.execute("UPDATE events SET done=1 WHERE actor=? AND kind='clouds' AND done=0", (WORLD,))
    clouds(db, Clock(db).minute)


def people(db):
    return [name for name, in db.execute("SELECT name FROM characters ORDER BY rowid")]


def journal(db, minute, text):
    db.execute("INSERT INTO journal(actor,target,note) VALUES (NULL,NULL,?)",
               (f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d} · {text}",))


def change(db, phase, minute):
    db.execute("INSERT OR REPLACE INTO meta VALUES ('weather',?)",
               (json.dumps(dict(phase=phase, id=f"weather:{minute}", since=minute)),))


def tell_all(db, kind, fact):
    for name in people(db):
        if not asleep(db, name):
            reviews.schedule(db, name, kind, name, fact)


def clouds(db, minute):
    change(db, "clouds", minute)
    queue(db, "storm", minute + weather.WARNING)
    journal(db, minute, "Dark clouds gathered over camp.")
    for name in people(db):
        if notice(db, name):
            reviews.schedule(db, name, "clouds", name, "You see dark clouds gathering.")


def storm(db, minute):
    """Send everyone out in the open back to camp. Return those who must choose again."""
    change(db, "storm", minute)
    queue(db, "clear", minute + weather.SHORTEST + roll(db, "length", minute) % (weather.LONGEST-weather.SHORTEST+1))
    journal(db, minute, "A storm broke. The forest and the training ground are closed.")
    caught = []
    for name in people(db):
        view = perspective(db, name)
        if view.location not in weather.CLOSED:
            continue
        if busy := current(db, name):
            finish(db, busy, minute, f"stopped {busy.kind} early and came back to camp soaked · the storm broke")
            caught.append(name)
        move(db, perspective(db, name), Event(f"storm:{minute}:{name}", minute, "storm", name, "camp"))
        # Whoever was helping, being helped or standing idle there carries on at camp.
        db.execute("UPDATE events SET location='camp' WHERE actor=? AND done=0", (name,))
    tell_all(db, "storm", "A storm just broke.")
    return caught


def clear(db, minute):
    db.execute("DELETE FROM meta WHERE key='weather'")
    journal(db, minute, "The storm passed.")
    tell_all(db, "cleared", "The storm has passed.")


def illness(db):
    return {name: (ill, place) for name, ill, place in db.execute("""
        SELECT name,json_extract(profile,'$.illness'),json_extract(profile,'$.location') FROM characters ORDER BY rowid""")}


def anyone_sick(db):
    return any(ill for ill, _ in illness(db).values())


def immune(db, name, minute):
    row = db.execute("SELECT value FROM meta WHERE key=?", ("immune:"+name,)).fetchone()
    return bool(row) and minute < int(row[0])


def infect(db, name, minute, why):
    profile, = db.execute("SELECT profile FROM characters WHERE name=?", (name,)).fetchone()
    before = json.loads(profile)
    after = before | {"illness": sickness.ONSET}
    db.execute("UPDATE characters SET profile=? WHERE name=?", (json.dumps(after), name))
    journal(db, minute, f"{name} {why}")
    reviews.changed(db, name, before, after)


def sick(db, minute):
    """Someone falls ill out of nowhere. True unless nobody can."""
    able = [name for name, (ill, _) in illness(db).items() if not ill and not immune(db, name, minute)]
    if able and not anyone_sick(db):
        infect(db, able[roll(db, "who", minute) % len(able)], minute, "fell ill.")
        return True


def spread(db, minute):
    """Each hour near someone visibly sick may pass it on."""
    now = illness(db)
    places = {place for ill, place in now.values() if ill >= sickness.VISIBLE}
    for name, (ill, place) in now.items():
        if place in places and not ill and not immune(db, name, minute) and roll(db, "catch", minute, name) % sickness.CATCHING == 0:
            infect(db, name, minute, "caught the illness.")


def recover(db, name, minute):
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("immune:"+name, str(minute+sickness.IMMUNE_MINUTES)))
    journal(db, minute, f"{name} is well again.")


def thieves(db):
    return db.execute("SELECT 1 FROM meta WHERE key='thieves' AND value='1'").fetchone() is not None


def set_thieves(db, on):
    db.execute("INSERT OR REPLACE INTO meta VALUES ('thieves',?)", (str(int(on)),))


def prowling(db):
    row = db.execute("SELECT value FROM meta WHERE key='prowl'").fetchone()
    return int(row[0]) if row else None


def about(db):
    """Whether a thief is waiting, or a theft is still fresh."""
    return bool(theft.now(db)) or prowling(db) is not None


def prowl(db, minute):
    """An outsider waits for a moment when nobody awake is at camp."""
    db.execute("INSERT OR REPLACE INTO meta VALUES ('prowl',?)", (str(minute),))
    strike(db, minute)


def rob(db, minute):
    """Take a sleeper's coins or part of the stores. False if there is nothing worth taking."""
    purses = {n: profile(db, n)["coins"] for n in people(db) if asleep(db, n) and profile(db, n)["location"] == "camp"}
    purses = {n: coins for n, coins in purses.items() if coins >= 3}
    stock = food.stock(db)
    if purses and (stock < 2 or roll(db, "loot", minute) % 2):
        victim = sorted(purses)[roll(db, "purse", minute) % len(purses)]
        amount = min(watching.TAKES, purses[victim])
        theft.put(db, dict(id=minute, minute=minute, thief=None, victim=victim, amount=amount))
        put(db, victim, coins=purses[victim]-amount)
    elif stock >= 2:
        theft.take(db, minute, None, None, (stock+1)//2)
    else:
        return False
    journal(db, minute, f"A stranger crept into camp. {theft.fact(theft.now(db)).capitalize() if not theft.now(db)['victim'] else theft.fact(theft.now(db))}.")
    for name in people(db):
        if (profile(db, name)["location"] in weather.OUTDOORS and profile(db, name)["location"] not in ("camp", lost.PLACE)
                and not asleep(db, name) and roll(db, "witness", minute, name) % SEEN == 0):
            save(db, name, Observation(f"answer:{minute}", minute, "seen", "stranger", "", "", profile(db, name)["location"],
                                       "a stranger was hurrying away from camp with a sack"))
    return True


def strike(db, minute):
    since = prowling(db)
    if since is None:
        return
    if not theft.now(db) and not theft.awake_at_camp(db) and rob(db, minute):
        db.execute("DELETE FROM meta WHERE key='prowl'")
        queue(db, "return", minute + 1440)
        queue(db, "cold", minute + watching.FRESH)
    elif minute-since >= PATIENCE:
        db.execute("DELETE FROM meta WHERE key='prowl'")
        journal(db, minute, "A thief gave up on a camp that was never empty.")
    else:
        queue(db, "thief", minute + PROWL)


def come_back(db, minute):
    """The thief tries again a day later. Whoever keeps watch catches them, and anyone else awake scares them off."""
    last, awake = theft.now(db), theft.awake_at_camp(db)
    if not last or last["thief"]:
        return
    guards = [n for n in awake if (busy := current(db, n)) and busy.kind == watching.KIND]
    if guards:
        if last["victim"]:
            put(db, last["victim"], coins=profile(db, last["victim"])["coins"]+last["amount"])
        else:
            food.store(db, last["amount"])
        said = f"{guards[0]} caught a stranger sneaking into camp, who gave back what was stolen"
        for name in awake:
            save(db, name, Observation(f"answer:{last['id']}", minute, "seen", "caught", "", "", "camp", said))
        journal(db, minute, said + ".")
        db.execute("DELETE FROM meta WHERE key='theft'")
        for name in guards:
            finish(db, current(db, name), minute, "stopped keeping watch · the thief was caught")
            if db.execute("SELECT 1 FROM meta WHERE key='autonomous' AND value='1'").fetchone():
                wait(db, perspective(db, name), PHYSICAL_INTERVAL)
    elif awake:
        journal(db, minute, "The thief came back, saw someone awake and left.")
    else:
        rob(db, minute)


def forget(db, minute):
    db.execute("DELETE FROM meta WHERE key='theft'")


def arrive(db, minute, family=False):
    visitors.put(db, "traveler", dict(id=minute, family=family, tale=roll(db, "tale", minute) % len(visiting.TALES)))
    queue(db, "leaves", minute + visiting.STAYS)
    journal(db, minute, "A traveler took a room at the inn.")
    for name in people(db):
        visitors.notice(db, name, minute)


def post(db, minute):
    visitors.put(db, "job", dict(id=minute))
    queue(db, "expires", minute + visiting.OPEN)
    journal(db, minute, f"A notice went up at the inn: {visiting.PAY} coins for two people to repair the bridge.")
    for name in people(db):
        visitors.notice(db, name, minute)


def approach(db, minute, foe=None, cause=""):
    """Something is on its way to camp. Only the forest shows it."""
    foe = foe or defending.FOES[roll(db, "foe", minute) % len(defending.FOES)]
    strength = defending.WEAKEST + roll(db, "strength", minute) % (defending.STRONGEST-defending.WEAKEST+1)
    attack.put(db, dict(id=minute, phase="tracks", foe=foe, strength=strength, prepared=0, cause=cause))
    queue(db, "raid", minute + defending.WARNING)
    journal(db, minute, f"{foe.capitalize()} are on their way to camp. Their tracks are in the forest.")
    for name in people(db):
        attack.notice(db, name, minute)


def strengthen(db):
    if (coming := attack.now(db)).get("phase") == "tracks":
        attack.put(db, coming | dict(prepared=min(defending.READY, coming["prepared"]+1)))


def spoil(db, minute):
    """Half the stores rot at once. Poor harvests and high prices are left for the NPCs to discover."""
    lost_food = (food.stock(db)+1)//2
    food.take(db, lost_food)
    left = market.stock(db, minute)
    db.execute("INSERT OR REPLACE INTO meta VALUES ('shortage',?)", (json.dumps(dict(since=minute)),))
    db.execute("INSERT OR REPLACE INTO meta VALUES ('market',?)", (json.dumps(dict(
        day=market.day(minute), extra=market.deliveries(db), left=left | {market.FOOD: min(left[market.FOOD], scarcity.STOCK)})),))
    queue(db, "harvest", minute + scarcity.DAYS*1440)
    journal(db, minute, f"A food shortage began. {lost_food} portion{'s' * (lost_food != 1)} of camp food spoiled.")
    for name in people(db) if lost_food else ():
        if profile(db, name)["location"] == "camp" and save(db, name, Observation(
                f"spoiled:{minute}", minute, "seen", "spoiled", "", "", "camp", "half of the food at camp had spoiled")):
            reviews.schedule(db, name, "spoiled", name, "Half of the food at camp has just spoiled.")


def put(db, name, **values):
    db.execute("UPDATE characters SET profile=json_patch(profile,?) WHERE name=?", (json.dumps(values), name))


def lose(db, minute):
    """Someone goes for a walk and loses their way. Those they leave behind only see them set out."""
    able = [n for n in people(db) if not asleep(db, n) and n not in occupied(db)
            for a in [profile(db, n)] if a["health"] >= 40 and a["illness"] < sickness.VISIBLE]
    if not able:
        return False
    name = able[roll(db, "stray", minute) % len(able)]
    if busy := current(db, name):
        finish(db, busy, minute, f"stopped {busy.kind} early and went for a walk")
    db.execute("UPDATE events SET done=1 WHERE actor=? AND done=0", (name,))
    move(db, perspective(db, name), Event(f"walk:{name}:{minute}", minute, "walk", name, "forest"))
    a = profile(db, name)
    put(db, name, location=lost.PLACE, health=min(a["health"], lost.HEALTH),
        **{key: min(100, a[key]+delta) for key, delta in lost.HURT.items()})
    fear.frighten(db, name, a["health"], minute, lost.PLACE, "deep in the forest")
    part = searching.PARTS[roll(db, "part", minute) % len(searching.PARTS)]
    db.execute("INSERT OR REPLACE INTO meta VALUES ('missing',?)", (json.dumps(dict(name=name, since=minute, part=part)),))
    save(db, name, Observation(f"lost:{minute}", minute, "self", "lost", name, None, lost.PLACE, f"{name} got lost in the forest"))
    queue(db, "home", minute+lost.LONGEST)
    journal(db, minute, f"{name} went for a walk, fell and got lost deep in the forest.")
    if db.execute("SELECT 1 FROM meta WHERE key='autonomous' AND value='1'").fetchone():
        wait(db, perspective(db, name), PHYSICAL_INTERVAL)
    return True


def ended(db, name, minute, why):
    """Whatever they were doing out there stops, and nobody is missing any more."""
    if busy := current(db, name):
        finish(db, busy, minute, why)
    db.execute("UPDATE events SET done=1 WHERE done=0 AND (actor=? OR (actor=? AND kind='home'))", (name, WORLD))
    db.execute("DELETE FROM meta WHERE key='missing'")


def come_home(db, name, minute):
    since = absence.missing(db)["since"]
    ended(db, name, minute, "stumbled out of the forest")
    put(db, name, location="forest")
    move(db, perspective(db, name), Event(f"home:{name}:{minute}", minute, "walk", name, "camp"))
    record(db, Event(f"returned:{name}:{minute}", minute, "returned", name, "camp"))
    journal(db, minute, f"{name} got back to camp alone after {(minute-since+30)//60} hours lost.")
    return True


def try_home(db, event):
    """One attempt in a few works out. The others lead to another part of the forest."""
    gone, minute = absence.missing(db), event.minute
    if not gone:
        return
    if roll(db, "way", minute) % lost.LUCK == 0:
        come_home(db, event.actor, minute)
        return
    gone["part"] = searching.PARTS[roll(db, "wander", minute) % len(searching.PARTS)]
    db.execute("UPDATE meta SET value=? WHERE key='missing'", (json.dumps(gone),))


def heard(db, name, begun, end):
    """Whether they called out at any point during a search."""
    return any(int(key.rsplit(":", 1)[1]) < end for key, in db.execute(
        "SELECT event_id FROM events WHERE actor=? AND kind=? AND minute>?", (name, lost.CALL, begun)))


def look_around(db, event):
    """End a search. Return whoever else is free to choose again because the search is over."""
    minute, place, gone = event.minute, event.location, absence.missing(db)
    begun = int(event.event_id.rsplit(":", 1)[1])
    if not gone or not (gone["part"] == place or heard(db, gone["name"], begun, minute)):
        for person in absence.absent(db, event.actor, minute):
            save(db, event.actor, Observation(f"{event.event_id}:{person}", minute, "self", "searched", event.actor, person, place,
                                              f"{event.actor} searched the {place} for {person} and found nobody"))
        return ()
    name = gone["name"]
    ended(db, name, minute, f"was found by {event.actor}")
    put(db, name, location=place)
    others = [n for n, in db.execute("SELECT actor FROM events WHERE kind=? AND location=? AND done=0 ORDER BY seq", (searching.KIND, place))]
    for other in others:
        finish(db, current(db, other), minute, f"stopped searching · {name} was found")
    for finder in (event.actor, *others):
        graph = world.load(db)
        note = world.apply(graph, dict(actor=name, target=finder, kind="rescued"))
        db.execute("UPDATE characters SET profile=? WHERE name=?", (json.dumps(graph.nodes[name]), name))
        db.execute("UPDATE relations SET bond=? WHERE source=? AND target=?", (json.dumps(graph[name][finder]), name, finder))
        db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)", (name, finder, note))
        record(db, Event(f"found:{finder}:{minute}", minute, "rescued", name, place, finder))
    for person in (name, *others):
        move(db, perspective(db, person), Event(f"back:{person}:{minute}", minute, "walk", person, "camp"))
    return [name, *others]


def happen(db, event, mind=None):
    """Apply one world event. Return the NPCs it left with nothing to do."""
    db.execute("UPDATE events SET done=1 WHERE event_id=?", (event.event_id,))
    if event.kind == "report":
        from . import recall
        recall.report(db, event.minute, mind)
        return ()
    if event.kind == "reference":
        from . import references
        references.ask(db, event.minute, mind)
        return ()
    if event.kind in ("guest", "offer"):
        if not visitors.get(db, "traveler" if event.kind == "guest" else "job"):
            (arrive if event.kind == "guest" else post)(db, event.minute)
        return ()
    if event.kind == "notice":
        if not quests.get(db):
            quests.post(db, event.minute)
        return ()
    if event.kind == "unposted":
        quests.expire(db, event.minute)
        return ()
    if event.kind == "fair":
        if not visitors.get(db, "festival"):
            announce(db, event.minute)
        return ()
    if event.kind == "post":
        bad_news(db, event.minute)
        return ()
    if event.kind == "opens":
        journal(db, event.minute, "The festival in town has opened.")
        for name in people(db):
            if celebrations.expected(db, name, event.minute) is not None:
                reviews.schedule(db, name, "festival", name, "The festival in town has just opened.")
        return ()
    if event.kind == "closes":
        if celebrations.close(db, event.minute):
            journal(db, event.minute, "The festival in town is over.")
        return ()
    if event.kind == "leaves":
        db.execute("DELETE FROM meta WHERE key='traveler'")
        journal(db, event.minute, "The traveler left the inn.")
        return ()
    if event.kind == "expires":
        if visitors.expire(db, event.minute):
            journal(db, event.minute, "The offer to repair the bridge ended.")
        return ()
    if event.kind == "pursuit":
        from . import chapters
        chapters.pursuit(db, event.minute)
        return ()
    if event.kind == "tracks":
        if not (attack.now(db) or absence.missing(db) or weather.now(db)):
            approach(db, event.minute)
        return ()
    if event.kind == "raid":
        journal(db, event.minute, f"{attack.now(db)['foe'].capitalize()} attacked the camp!")
        queue(db, "raided", event.minute + defending.LASTS)
        return attack.begin(db, event.minute)
    if event.kind == "raided":
        fact, hurt, free = attack.end(db, event.minute, lambda *key: roll(db, event.minute, *key))
        journal(db, event.minute, fact[0].upper()+fact[1:]+"." + (" Hurt: " + ", ".join(hurt) + "." if hurt else " Nobody was hurt."))
        for name in list(dict.fromkeys(free)):
            notice(db, name)
        return list(dict.fromkeys(free))
    if event.kind == "prowl":
        if not (about(db)):
            prowl(db, event.minute)
        return ()
    if event.kind in ("thief", "return", "cold"):
        dict(thief=strike, **{"return": come_back}, cold=forget)[event.kind](db, event.minute)
        return ()
    if event.kind == "spoil":
        if not (absence.missing(db) or shortage.now(db)):
            spoil(db, event.minute)
        return ()
    if event.kind == "harvest":
        db.execute("DELETE FROM meta WHERE key='shortage'")
        journal(db, event.minute, "The forest and the market have plenty of food again.")
        return ()
    if event.kind == "home":
        name = absence.missing(db).get("name")
        return [name] if name and come_home(db, name, event.minute) else ()
    if event.kind == "lost":
        if not (absence.missing(db) or weather.now(db) or anyone_sick(db)):
            lose(db, event.minute)
        return ()
    if absence.missing(db) and event.kind in ("sick", "clouds"):
        return ()
    if event.kind == "sick":
        sick(db, event.minute)
        return ()
    return dict(clouds=clouds, storm=storm, clear=clear)[event.kind](db, event.minute) or ()
