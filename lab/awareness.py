"""Run the real decision code in a throwaway save, with and without one change."""
from functools import lru_cache
import json
from pathlib import Path
import sqlite3
import tempfile

import world
from actions import defending, market, money, questing, searching
from actions import sleeping
from motivation.goals import GOALS, HOUR
from simulation import absence, activities as sim, attack, distance, favors, goals, happenings, letters, plans, quests, shortage, social, theft, visitors
from simulation.events import Event, Observation
from simulation.knowledge import share
from simulation.memory import impressions, memory_text, recall, warmth
from simulation.perception import perspective, record, save
from simulation.helping import helpable
from simulation.talking import partners

NAMES = list(world.PROFILES)
PLACES = {"library": "study", "training ground": "train", "camp": "rest", "inn": "rest"}
BONDS = {"Friend": dict(trust=95, friendship=95), "Neutral": {},
         "Betrayer": dict(trust=20, friendship=35, resentment=60)}
# What the other person did two days before the case starts.
PAST = {"Friend": "rescued", "Betrayer": "betrayed"}
START = 3*1440 + 9*60
ARRIVALS = ["Already there", "Walks in later"]
WHY = dict(avoid="avoiding them", join="joining them")


@lru_cache(1)
def blank():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "lab.db"
        world.init(path)
        db = sqlite3.connect(path)
        # Everyone starts out of sight, so only the people in a case can matter.
        db.execute("UPDATE characters SET profile=json_set(profile,'$.location','road')")
        # Nobody is short of coins, so work only matters in a case about it.
        db.execute("UPDATE characters SET profile=json_set(profile,'$.coins',?)", (money.SAVINGS,))
        # Potions only matter in a case about them.
        db.execute("UPDATE characters SET profile=json_set(profile,'$.potions',0)")
        db.execute("UPDATE meta SET value='lab' WHERE key='seed'")
        db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START),))
        db.commit()
        data = db.serialize()
        db.close()
        return data


def stage(actor, **attrs):
    db = sqlite3.connect(":memory:")
    db.deserialize(blank())
    with db:
        change(db, actor, location="camp", **attrs)
    return db


def change(db, actor, **attrs):
    db.execute("UPDATE characters SET profile=json_patch(profile,?) WHERE name=?", (json.dumps(attrs), actor))


def outcome(db, actor):
    """What the NPC is doing now, and the cause saved with that choice."""
    row = db.execute("SELECT event_id,kind,location FROM events WHERE actor=? AND done=0 AND kind NOT IN ('idle','react')",
                     (actor,)).fetchone()
    if not row:
        return "idle", "nothing appeals"
    cause = json.loads(db.execute("SELECT value FROM meta WHERE key=?", ("choice:"+actor,)).fetchone()[0])["cause"]
    return f"{row[1]} · {row[2]}", WHY.get(cause, cause)


def decide(db, actor):
    with db:
        sim.choose_next(db, actor)
    return outcome(db, actor)


def state_saves(character, decided=True, **attrs):
    """The same moment, first rested and calm, then in the given state."""
    saves = stage(character), stage(character, **attrs)
    for db in saves if decided else ():
        decide(db, character)
    return saves


def situation_saves(character, fatigue, other, bond, place, timing, noticed, hours, decided=True):
    """The same moment, first alone, then with someone at a place the NPC may know about."""
    if character == other:
        raise ValueError
    mood = dict(fatigue=fatigue, energy=100-fatigue)
    alone = stage(character, **mood)
    if decided:
        decide(alone, character)
    db = stage(character, **mood)
    later = timing == "Walks in later"
    with db:
        db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?",
                   (json.dumps(BONDS[bond]), character, other))
        if bond in PAST:
            record(db, Event("lab:past", START-2880, PAST[bond], character, "camp", other))
        # Setting off from camp is noticed there. Coming in from the road is not.
        change(db, other, fatigue=20, location="camp" if noticed and not later else "road")
        if later:
            sim.choose_next(db, character)
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
    if later:
        sim.advance(db, START+30)
    with db:
        sim.start(db, PLACES[place], other, place)
    if later:
        # Undecided stops just before the ten-minute review, with the arrival in plain sight.
        sim.advance(db, START+(45 if decided else 39))
    else:
        sim.advance(db, START+60*hours)
    # What they knew when deciding, before walking in on anyone.
    facts = [m.fact for m in perspective(db, character).memories if m.subject == other and m.kind == "whereabouts"]
    if decided and not later:
        decide(db, character)
    return alone, db, facts[0] if facts else "nothing"


def state(character, **attrs):
    before, after = state_saves(character, **attrs)
    now, why = outcome(after, character)
    return {"Rested and calm": outcome(before, character)[0], "In this state": now, "Why": why}


def situation(character, fatigue, other, *rest, **named):
    alone, db, knows = situation_saves(character, fatigue, other, *rest, **named)
    decision, why = outcome(db, character)
    return {"Alone": outcome(alone, character)[0], "With them": decision,
            "Knows": knows, "Why": why}


# How the other person looks from the NPC's side: kind, and whether the NPC is its subject.
EPISODES = {"They betrayed me": ("betrayed", True), "They rescued me": ("rescued", True),
            "They apologized": ("repair", True), "They walked out on me": ("avoided", False),
            "We won a quest": ("success", True), "We failed a quest": ("failure", True),
            "We helped villagers": ("help", True), "We spent time together": ("together", True)}
SOURCES = ["Lived it", "Saw it", "Was told"]


def memory_saves(character, other, event, times, days, source, decided=True):
    """The same moment, without and with something that happened days ago, once a day before that."""
    if character == other:
        raise ValueError
    now = 100*1440 + 9*60
    before, after = stage(character), stage(character)
    for db in (before, after):
        with db:
            db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(now),))
    kind, subject = EPISODES[event]
    # Something seen or heard happened to someone else.
    me = character if source == "Lived it" else next(n for n in NAMES if n not in (character, other))
    a, b = (me, other) if subject else (other, me)
    how = {"Lived it": "self", "Saw it": "seen", "Was told": f"told:{me}"}[source]
    with after:
        graph = world.load(after)
        for i in range(times):
            save(after, character, Observation(f"lab:{i}", now-1440*(days+i), how, kind, a, b, "camp", event))
            if source == "Lived it" and kind in world.EVENTS:
                world.apply(graph, dict(actor=a, target=b, kind=kind))
        after.execute("UPDATE relations SET bond=? WHERE source=? AND target=?",
                      (json.dumps(graph[character][other]), character, other))
    for db in (before, after) if decided else ():
        decide(db, character)
    return before, after


def memory(character, other, *rest, **named):
    before, db = memory_saves(character, other, *rest, **named)
    minute = perspective(db, character).minute
    found = [memory_text(character, e) for e in recall(db, character, minute)]
    result = {"Remembers": "nothing" if not found else "vaguely" if "vaguely" in found[0] else "clearly",
              "Impression": impressions(db, character, minute).get(other, "none"),
              "Warmth": warmth(db, character, minute).get(other, 0)}
    before.close()
    db.close()
    return result


DOING = ["Nothing", "Studying", "Training", "Resting", "Sleeping"]
ASKED = ["Never", "Talked an hour ago", "Turned down an hour ago"]


def talk_saves(character, other, bond, doing, asked, decided=True):
    if character == other:
        raise ValueError
    place = dict(Nothing="camp", Studying="library", Training="training ground", Resting="inn", Sleeping="inn")[doing]
    alone, db = stage(character), stage(character)
    for save_db in (alone, db):
        with save_db:
            change(save_db, character, location=place)
            save_db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?",
                            (json.dumps(BONDS[bond]), character, other))
            if bond in PAST:
                record(save_db, Event("lab:past", START-2880, PAST[bond], character, place, other))
            if asked != "Never":
                kind = "talked" if asked == ASKED[1] else "refused"
                save(save_db, character, Observation("lab:asked", START-60, "self", kind,
                                                      character, other, place, ""))
    with db:
        if doing == "Nothing":
            change(db, other, location=place)
        else:
            change(db, other, fatigue=sleeping.EXHAUSTED if doing == "Sleeping" else 20)
            sim.start(db, "sleep" if doing == "Sleeping" else PLACES[place], other, place)
    return alone, db


def talking(character, other, bond, doing, asked):
    alone, db = talk_saves(character, other, bond, doing, asked)
    allowed = other in partners(db, character)
    alone.close()
    db.close()
    why = "they are asleep" if doing == "Sleeping" else {
        ASKED[0]: "they are here", ASKED[1]: "they talked recently", ASKED[2]: "they were turned down"}[asked]
    return {"Can talk": allowed, "Why": why}


CONDITIONS = {"Fine": {}, "Tired": dict(fatigue=65, energy=35), "Hurt": dict(health=40, pain=50),
              "Tired and hurt": dict(fatigue=85, energy=15, health=40, pain=50)}
HELPED = ["Never", "Helped an hour ago", "Turned down an hour ago"]


def help_saves(character, other, bond, condition, before, decided=True):
    """The same moment, with the other person fine and then in the given condition."""
    if character == other:
        raise ValueError
    saves = []
    for looks in ("Fine", condition):
        db = stage(character)
        with db:
            change(db, other, location="camp", **CONDITIONS[looks])
            db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?",
                       (json.dumps(BONDS[bond]), character, other))
            if bond in PAST:
                record(db, Event("lab:past", START-2880, PAST[bond], character, "camp", other))
            if before == HELPED[2]:
                record(db, Event("lab:help", START-60, "unaided", character, "camp", other))
            elif before == HELPED[1]:
                record(db, Event("lab:help", START-60, "aided", other, "camp", character))
                for kind in ("tended", "fed"):
                    db.execute("INSERT INTO events(event_id,minute,kind,actor,location,target,done) VALUES (?,?,?,?,?,?,1)",
                               (f"{kind}:{other}:{character}:{START-90}", START-60, kind, other, "camp", character))
        saves.append(db)
    return saves


WEATHER = ["Clouds gather", "Storm"]


def storm_saves(character, weather, place, food, hunger, fatigue, decided=True):
    """The same moment, first under a clear sky and then in the given weather."""
    saves = []
    for sky in ("Clear", weather):
        db = stage(character, hunger=hunger, fatigue=fatigue, energy=100-fatigue)
        with db:
            change(db, character, location=place)
            db.execute("UPDATE meta SET value=? WHERE key='food'", (str(food),))
            db.execute("INSERT INTO meta VALUES (?,?)", ("food:"+character, food))
            if sky != "Clear":
                (happenings.storm if sky == "Storm" else happenings.clouds)(db, START)
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def storm(character, weather, place, food, hunger, fatigue):
    clear, db = storm_saves(character, weather, place, food, hunger, fatigue, decided=False)
    # What they know when deciding, before a walk shows them the sky.
    a = perspective(db, character).attributes
    for side in (clear, db):
        decide(side, character)
    result = {"Clear sky": outcome(clear, character)[0], "In this weather": outcome(db, character)[0],
              "Knows about": "the storm" if a.get("storm") else "the clouds" if a.get("clouds") else "nothing"}
    clear.close()
    db.close()
    return result


TOLD = ["Nothing", "Food has sold out"]


def town_saves(character, coins, food, hurt, told, decided=True):
    """The same moment, first without a single coin and then with some. A companion may be hurt beside them."""
    saves = []
    other = next(n for n in NAMES if n != character)
    for purse in (0, coins):
        db = stage(character, coins=purse)
        with db:
            db.execute("UPDATE meta SET value=? WHERE key='food'", (str(food),))
            if hurt:
                change(db, other, location="camp", health=40, pain=50)
            if told != TOLD[0]:
                save(db, character, Observation(market.sold_out(market.FOOD, START), START-10, f"told:{other}", "soldout", "", "",
                                                market.PLACE, "the market had sold out of food"))
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def town(character, coins, food, hurt, told):
    broke, db = town_saves(character, coins, food, hurt, told, decided=False)
    able = [market.GOODS[k] for k in market.GOODS if not market.blocked(perspective(db, character), k)]
    for side in (broke, db):
        decide(side, character)
    result = {"Without coins": outcome(broke, character)[0], "With these coins": outcome(db, character)[0],
              "Could buy": " or ".join(able) or "nothing"}
    broke.close()
    db.close()
    return result


WHO = ["They are", "A companion is"]


def sick_saves(character, who, illness, medicine, coins, decided=True):
    """The same moment, first with everyone well and then with someone ill beside them, or ill themselves."""
    saves = []
    patient = character if who == WHO[0] else next(n for n in NAMES if n != character)
    for ill in (0, illness):
        db = stage(character, medicine=medicine, coins=coins)
        with db:
            change(db, patient, location="camp", illness=ill)
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def sick(character, who, illness, medicine, coins):
    well, db = sick_saves(character, who, illness, medicine, coins, decided=False)
    aids = [aid for found in helpable(db, character).values() for aid in found]
    for side in (well, db):
        decide(side, character)
    result = {"Everyone well": outcome(well, character)[0], "Someone sick": outcome(db, character)[0],
              "Can look after them": "nurse" in aids}
    well.close()
    db.close()
    return result


def shortage_saves(character, food, hunger, coins, pact, decided=True):
    """The same moment, first with plenty and then knowing that forest and market have little. Food at camp is the same."""
    saves = []
    other = next(n for n in NAMES if n != character)
    for short in (False, True):
        db = stage(character, hunger=hunger, coins=coins)
        with db:
            db.execute("UPDATE meta SET value=? WHERE key='food'", (str(food),))
            if short:
                db.execute("INSERT INTO meta VALUES ('shortage',?)", (json.dumps(dict(since=START-600)),))
                shortage.learn(db, character, START-300, "scarce", "forest")
                shortage.learn(db, character, START-200, "dear", "town")
                if pact:
                    shortage.agree(db, character, other, START-100, "camp", "lab:pact")
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def short(character, food, hunger, coins, pact):
    plenty, db = shortage_saves(character, food, hunger, coins, pact, decided=False)
    able = not market.blocked(perspective(db, character), market.FOOD)
    for side in (plenty, db):
        decide(side, character)
    result = {"Plenty everywhere": outcome(plenty, character)[0], "Food is short": outcome(db, character)[0], "Could buy food": able}
    plenty.close()
    db.close()
    return result


TIDINGS = ["A festival is on", "They got bad news", "The other got bad news"]


def tidings_saves(character, other, bond, tiding, loneliness, fatigue, decided=True):
    """The same evening beside someone at camp, first an ordinary one and then with a festival in town or a letter from home."""
    if character == other:
        raise ValueError
    evening = START - 9*60 + 18*60
    saves = []
    for new in (False, True):
        db = stage(character, loneliness=loneliness, fatigue=fatigue, energy=100-fatigue)
        with db:
            db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(evening),))
            change(db, other, location="camp")
            db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?", (json.dumps(BONDS[bond]), character, other))
            if bond in PAST:
                record(db, Event("lab:past", START-2880, PAST[bond], character, "camp", other))
            if new and tiding == TIDINGS[0]:
                visitors.put(db, "festival", dict(start=evening))
                save(db, character, Observation(f"festival:{evening}", evening-1440, "seen", "festival", "", "", "town", "a festival was announced in town"))
            elif new:
                letters.deliver(db, character if tiding == TIDINGS[1] else other, evening-60, 0)
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def tidings(character, other, bond, tiding, loneliness, fatigue):
    plain, db = tidings_saves(character, other, bond, tiding, loneliness, fatigue, decided=False)
    able = "comfort" in helpable(db, character).get(other, ())
    for side in (plain, db):
        decide(side, character)
    result = {"Ordinary evening": outcome(plain, character)[0], "After the news": outcome(db, character)[0], "Could comfort them": able}
    plain.close()
    db.close()
    return result


GUESTS = ["A traveler", "A job for two"]


def visitor_saves(character, other, bond, guest, coins, fatigue, decided=True):
    """The same moment at the inn beside someone, on an ordinary day and then with something new there."""
    if character == other:
        raise ValueError
    saves = []
    for new in (False, True):
        db = stage(character, coins=coins, fatigue=fatigue, energy=100-fatigue)
        with db:
            for name in (character, other):
                change(db, name, location="inn")
            db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?", (json.dumps(BONDS[bond]), character, other))
            if bond in PAST:
                record(db, Event("lab:past", START-2880, PAST[bond], character, "inn", other))
            if new:
                (happenings.arrive if guest == GUESTS[0] else happenings.post)(db, START)
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def visited(character, other, bond, guest, coins, fatigue):
    plain, db = visitor_saves(character, other, bond, guest, coins, fatigue, decided=False)
    able = ("repair bridge", "river") in sim.feasible(db, character, joint=True)
    for side in (plain, db):
        decide(side, character)
    result = {"Ordinary day": outcome(plain, character)[0], "Something new": outcome(db, character)[0], "Could take the job with them": able}
    plain.close()
    db.close()
    return result


DANGER = ["Tracks were found", "The attack has begun"]


def attack_saves(character, other, bond, danger, health, fear, decided=True):
    """The same moment beside someone at camp, first in peace and then with an attack coming or under way."""
    if character == other:
        raise ValueError
    saves = []
    for peace in (True, False):
        db = stage(character, health=health, fear=fear)
        with db:
            change(db, other, location="camp")
            db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?", (json.dumps(BONDS[bond]), character, other))
            if bond in PAST:
                record(db, Event("lab:past", START-2880, PAST[bond], character, "camp", other))
            if not peace:
                begun = danger == DANGER[1]
                attack.put(db, dict(id=START-100, phase="raid" if begun else "tracks", foe="wolves", strength=110, prepared=0, ends=START+defending.LASTS))
                if not begun:
                    save(db, character, Observation(f"tracks:{START-100}", START-60, "seen", "tracks", "", "", "forest", attack.tracks("wolves")))
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def attacked(character, other, bond, danger, health, fear):
    peace, db = attack_saves(character, other, bond, danger, health, fear, decided=False)
    able = other in attack.can_protect(db, perspective(db, character))
    for side in (peace, db):
        decide(side, character)
    result = {"In peace": outcome(peace, character)[0], "In danger": outcome(db, character)[0], "Could protect them": able}
    peace.close()
    db.close()
    return result


def fear_saves(character, health, fear, potions, friend, decided=True):
    """The same moment with the same body, first calm and then still frightened by a wound from the night before."""
    if character == friend:
        raise ValueError
    saves = []
    for scared in (False, True):
        db = stage(character, health=health, potions=potions, fear=fear if scared else 0)
        with db:
            if friend != "Nobody":
                change(db, friend, location="camp")
                db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?", (json.dumps(BONDS["Friend"]), character, friend))
            if scared:
                save(db, character, Observation("lab:mauled", START-600, "self", "mauled", character, None, "camp",
                                                f"{character} got badly hurt when wolves attacked the camp"))
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def afraid(character, health, fear, potions, friend):
    """What each does first, and how many potions the frightened one still has two hours later."""
    calm, db = fear_saves(character, health, fear, potions, friend, decided=False)
    with db:
        db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
    for side in (calm, db):
        decide(side, character)
    result = {"Calm": outcome(calm, character)[0], "Afraid": outcome(db, character)[0]}
    sim.advance(db, START+120)
    result["Potions left after two hours"] = perspective(db, character).attributes["potions"]
    calm.close()
    db.close()
    return result


FELT = ["Grief", "Anger"]


def feeling_saves(character, feeling, strength, fatigue, sleepiness, hunger, beside, decided=True):
    """The same body and the same hour, first calm and then with a strong feeling."""
    if character == beside:
        raise ValueError
    saves = []
    for felt in (False, True):
        db = stage(character, fatigue=fatigue, energy=100-fatigue, sleepiness=sleepiness, hunger=hunger, **({feeling.lower(): strength} if felt else {}))
        with db:
            if beside != "Nobody":
                change(db, beside, location="camp")
            if felt and feeling == "Grief":
                letters.deliver(db, character, START-60, 0)
                change(db, character, grief=strength)
            if felt and feeling == "Anger" and beside != "Nobody":
                record(db, Event("lab:slap", START-60, "struck", character, "camp", beside))
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def moved(character, feeling, strength, fatigue, sleepiness, hunger, beside):
    """What each does first."""
    result = {}
    for title, db in zip(("Calm", "Moved"), feeling_saves(character, feeling, strength, fatigue, sleepiness, hunger, beside, decided=False)):
        with db:
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
        result[title] = decide(db, character)[0]
        if result[title].startswith("idle") and (row := db.execute("SELECT note FROM journal WHERE actor=? AND note LIKE '%chose to shout%'", (character,)).fetchone()):
            result[title] = "shout"
        db.close()
    return result


LEARNED = ["Food was stolen", "Food was stolen, and by whom"]


def theft_saves(character, other, bond, learned, fatigue, decided=True):
    """The same moment beside someone, first with nothing stolen and then after a theft."""
    if character == other:
        raise ValueError
    saves = []
    for stolen in (False, True):
        db = stage(character, fatigue=fatigue, energy=100-fatigue)
        with db:
            change(db, other, location="camp")
            db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?", (json.dumps(BONDS[bond]), character, other))
            if bond in PAST:
                record(db, Event("lab:past", START-2880, PAST[bond], character, "camp", other))
            absence.keep(db, character, {other: [START, "at camp", 0]})
            if stolen:
                theft.take(db, START-300, None, None, 3)
                theft.notice(db, character, START-60)
                if learned == LEARNED[1]:
                    save(db, character, Observation(f"answer:{START-300}", START-300, "seen", "stranger", "", "", "forest",
                                                    "a stranger was hurrying away from camp with a sack"))
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def stolen(character, other, bond, learned, fatigue):
    calm, db = theft_saves(character, other, bond, learned, fatigue, decided=False)
    accuse = "accuse:theft" in theft.moves(db, character, other, START)
    for side in (calm, db):
        decide(side, character)
    result = {"Nothing stolen": outcome(calm, character)[0], "After a theft": outcome(db, character)[0], "Could accuse them": accuse}
    calm.close()
    db.close()
    return result


def missing_saves(character, other, bond, hours, fatigue, looked, decided=True):
    """The same moment, first with the other person seen just now and then not seen for some hours."""
    if character == other:
        raise ValueError
    saves = []
    for ago in (0, hours):
        db = stage(character, fatigue=fatigue, energy=100-fatigue)
        with db:
            db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?", (json.dumps(BONDS[bond]), character, other))
            if bond in PAST:
                record(db, Event("lab:past", START-2880, PAST[bond], character, "camp", other))
            absence.keep(db, character, {other: [START-ago*60, "leaving for the forest", ago]})
            absence.sighting(db, character, other)
            if looked and ago:
                save(db, character, Observation("lab:searched", START-60, "self", "searched", character, other, searching.PARTS[0], ""))
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def missing(character, other, bond, hours, fatigue, looked):
    seen, db = missing_saves(character, other, bond, hours, fatigue, looked, decided=False)
    knows = other in absence.absent(db, character, START)
    for side in (seen, db):
        decide(side, character)
    result = {"Seen just now": outcome(seen, character)[0], "Not seen for hours": outcome(db, character)[0],
              "Thinks they are missing": knows}
    seen.close()
    db.close()
    return result


def helping(character, other, bond, condition, before):
    fine, db = help_saves(character, other, bond, condition, before)
    aids = helpable(db, character).get(other, [])
    fine.close()
    db.close()
    words = dict(tend="treat their wounds", feed="cook for them")
    why = "they look fine" if condition == "Fine" else {
        HELPED[0]: "it shows", HELPED[1]: "they were just helped", HELPED[2]: "they turned help down"}[before]
    return {"Can offer to": " or ".join(words[aid] for aid in aids) or "nothing", "Why": why}


APOLOGIES = ["No apology yet", "Asked for time 6 hours ago", "Asked for time a day ago"]


def apology_saves(character, other, before, decided=True):
    """The same two people, with and without a betrayal two days ago."""
    from simulation import social
    from simulation.talking import chat
    if character == other:
        raise ValueError
    calm, hurt = stage(character), stage(character)
    for db in (calm, hurt):
        with db:
            change(db, other, location="camp", forgivingness=35)
            if db is hurt:
                db.execute("UPDATE meta SET value=? WHERE key='minute'", (START-2880,))
                world.apply_change(db, world.load(db), dict(kind="betrayed", actor=other, target=character))
                if before != APOLOGIES[0]:
                    elapsed = 360 if before == APOLOGIES[1] else 1440
                    db.execute("UPDATE meta SET value=? WHERE key='minute'", (START-elapsed,))
                    chat(db, character, other, social, apologize=True)
                db.execute("UPDATE meta SET value=? WHERE key='minute'", (START,))
            if decided:
                db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
                sim.choose_next(db, character)
    return calm, hurt


def apologizing(character, other, before):
    from simulation import social
    result = {}
    for title, db in zip(("Without betrayal", "After betrayal"), apology_saves(character, other, before, False)):
        result[title] = any(s.kind == "apologize@"+other for s in social.scores(db, perspective(db, character)))
        db.close()
    return result


HEARD = ["Told by them", "Told by someone else", "Told, but saw them go to the inn", "Not told"]


STANDING = ["Keeping away from them", "A friend", "Nothing special"]


def plan_saves(character, other, standing, heard, decided=True):
    """Noon, with someone who means to study at the library that afternoon. First without knowing it, then as told."""
    if character == other:
        raise ValueError
    third = next(n for n in NAMES if n not in (character, other))
    saves = []
    for told in (False, True):
        db = stage(character)
        with db:
            for name in (other, third):
                change(db, name, location="camp")
            if standing == STANDING[0]:
                world.apply_change(db, world.load(db), dict(kind="struck", actor=character, target=other))
                distance.act(db, character, "distance@"+other, START, "that slap still hurts")
            elif standing == STANDING[1]:
                db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?", (json.dumps(BONDS["Friend"]), character, other))
            plans.make(db, perspective(db, other), "study@library:afternoon", "it suits them")
            route = [other, character] if heard != HEARD[1] else [other, third, character]
            for teller, listener in zip(route, route[1:]) if told and heard != HEARD[3] else ():
                key, = db.execute("SELECT id FROM observations WHERE observer=? AND kind='plan'", (teller,)).fetchone()
                share(db, teller, listener, key, START, "camp")
            db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START+180),))
            if heard == HEARD[2]:
                sim.start(db, "work", other)
            else:
                # Out of sight, so only what they were told can matter.
                change(db, other, location="road")
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def planning(character, other, standing, heard):
    result = {}
    for title, db in zip(("Without knowing", "As told"), plan_saves(character, other, standing, heard, decided=False)):
        if title == "As told":
            result["Expects them at"] = perspective(db, character).attributes.get("ahead", {}).get(other, {}).get("place", "nowhere")
        result[title] = decide(db, character)[0]
        db.close()
    return result


CAUSES = {quest.aim: key for key, quest in questing.QUESTS.items()}
MOODS = ["Fit", "Exhausted", "Resents them", "Keeps away from the third"]


def quest_saves(character, other, quest, state, decided=True):
    """Two people at camp. First without a quest, then with one that this character has read about at the inn."""
    if character == other:
        raise ValueError
    third = next(n for n in NAMES if n not in (character, other))
    saves = []
    for posted in (False, True):
        db = stage(character)
        with db:
            for name in (other, third):
                change(db, name, location="camp")
            if state == MOODS[1]:
                change(db, other, fatigue=85, energy=20)
            if state == MOODS[2]:
                db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?", (json.dumps(BONDS["Betrayer"]), other, character))
            if posted:
                quests.post(db, START, CAUSES[quest])
                save(db, character, Observation(quests.key_of(quests.get(db)), START, "seen", "quest", "", "", "inn", f"a notice at the inn offered coins to a party that would {quest}"))
                if state == MOODS[3]:
                    # The third has already agreed, and the one asked now has a reason to stay clear of them.
                    quests.settle(db, character, third, "accept:quest", None, START, "camp")
                    world.apply_change(db, world.load(db), dict(kind="struck", actor=other, target=third))
                    distance.act(db, other, "distance@"+third, START, "that slap still hurts")
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def quest(character, other, quest, state):
    result = {}
    for title, db in zip(("Without a quest", "With one"), quest_saves(character, other, quest, state, decided=False)):
        result[title] = decide(db, character)[0]
        if title == "With one":
            view = perspective(db, other)
            choices = quests.replies(db, other, character, START)
            counts = [quests.answer(db, view, character, choices, roll)[0] for roll in range(17)]
            result["Asked to come, they say"] = ", ".join(f"{c.removesuffix(':quest')} {counts.count(c)} of 17" for c in dict.fromkeys(counts))
        db.close()
    return result


WENT = {"Went well": 65, "Went badly": 35, "Never done": None}
TOGETHER = {"train": "training ground", "study": "library"}


def liking_saves(character, other, activity, went, decided=True):
    """Someone is where the activity happens. First without a shared past, then after doing it together four times."""
    if character == other:
        raise ValueError
    saves = []
    for value in (None, WENT[went]):
        db = stage(character)
        with db:
            change(db, other, location=TOGETHER[activity])
            if value is not None:
                db.execute("INSERT INTO meta VALUES (?,?)", ("company:"+character, json.dumps({activity: {other: [4, value, START-1440]}})))
            record(db, Event("seen", START, "look", other, TOGETHER[activity]))
            save(db, character, Observation("seen", START-30, "seen", "whereabouts", other, None, TOGETHER[activity], f"{other} is at the {TOGETHER[activity]}"))
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def liking(character, other, activity, went):
    result = {}
    plan = f"{activity}@{TOGETHER[activity]}"
    for title, db in zip(("Without a past", "After it"), liking_saves(character, other, activity, went, decided=False)):
        view = perspective(db, character)
        # The same invitation with every roll that can matter.
        yes = sum(social.answer(view, other, ["accept:"+plan, "later:"+plan, "refuse:"+plan], 0, roll)[0].startswith("accept") for roll in range(17))
        result[title+", says yes"] = f"{yes} of 17"
        result[title] = decide(db, character)[0]
        db.close()
    return result


AFTER = ["Slapped an hour ago", "Keeps away since yesterday", "Asked them for space", "Accepted an apology", "Decided it is over"]


def distance_saves(character, other, after, place, decided=True):
    """The same moment with someone last seen at a place, first as usual and then after they slapped the character."""
    if character == other:
        raise ValueError
    saves = []
    for hurt in (False, True):
        db = stage(character)
        with db:
            change(db, other, location="camp", fatigue=40, energy=60)
            if hurt:
                db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START-(60 if after == AFTER[0] else 1500)),))
                world.apply_change(db, world.load(db), dict(kind="struck", actor=character, target=other))
                if after != AFTER[0]:
                    distance.act(db, character, "distance@"+other, START-1500, "it still hurts")
                if after == AFTER[2]:
                    distance.told(db, character, other, "accept:space", START-600, "camp", "")
                if after == AFTER[3]:
                    world.apply_change(db, world.load(db), dict(kind="repair", actor=character, target=other))
                if after == AFTER[4]:
                    distance.act(db, character, "near@"+other, START-60, "it hurts less now")
                db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START),))
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.start(db, "study" if place == "library" else "rest", other, place)
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def apart(character, other, after, place):
    calm, db = distance_saves(character, other, after, place, decided=False)
    view = perspective(db, character)
    free = [verb for verb in ("distance", "space", "near") if any(key.split("@")[0] == verb for key in (
        *distance.offered(db, view), *(["space@"+other] if distance.can_ask(db, character, other, START) else [])))]
    result = {"Can decide to": ", ".join(dict(distance="keep away", space="ask for space", near="stop keeping away")[v] for v in free) or "nothing"}
    for title, save_ in (("Without the slap", calm), ("After it", db)):
        result[title] = decide(save_, character)[0]
        save_.close()
    return result


STEPS = ["Just set", "Today's hours are done", "Only the last step is left"]
OWN = {name: next(key for key, goal in GOALS.items() if name in goal.fits) for name in NAMES}


def goal_saves(character, step, fatigue, food, decided=True):
    """The same moment, first without a goal of their own and then with the one that suits them best."""
    saves = []
    for has in (False, True):
        db = stage(character, fatigue=fatigue, energy=100-fatigue)
        with db:
            db.execute("UPDATE meta SET value=? WHERE key='food'", (str(food),))
            if has:
                goals.take(db, character, OWN[character], START-1440, "")
                goal = goals.get(db, character)
                if GOALS[goal["key"]].test and step != STEPS[0]:
                    done = 4*HOUR if step == STEPS[1] else GOALS[goal["key"]].amount
                    goals.put(db, character, goal | dict(progress=done, last=START-60, today=[START//1440, 4*HOUR]))
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def goal(character, step, fatigue, food):
    without, db = goal_saves(character, step, fatigue, food)
    result = {"Without a goal": outcome(without, character)[0], "With a goal": outcome(db, character)[0],
              "Goal": goals.summary(perspective(db, character).attributes)}
    without.close()
    db.close()
    return result


BETWEEN = ["Ill, no medicine", "No coins left", "Carries what they asked for", "Owes them coins", "Is owed coins, overdue"]


def favor_saves(character, other, between, coins, decided=True):
    """The same moment beside someone, first with nothing between them and then with a reason to ask, pay or hand something over."""
    if character == other:
        raise ValueError
    saves = []
    for has in (False, True):
        db = stage(character, coins=coins)
        with db:
            change(db, other, location="camp")
            ill = between == BETWEEN[0]
            if ill or between == BETWEEN[2]:
                # Only the errand differs, not the illness or the bag.
                change(db, character if ill else other, illness=60)
                change(db, character, medicine=0 if ill else 1)
                if ill and not has:
                    change(db, other, location="road")
            if has and between == BETWEEN[1]:
                change(db, character, coins=0)
            if has and between == BETWEEN[2]:
                favors.add(db, kind="errand", buyer=character, asker=other, item="medicine", made=START-300)
            if has and between == BETWEEN[3]:
                favors.owe(db, character, other, favors.LOAN, START-favors.DUE+600, "a loan")
            if has and between == BETWEEN[4]:
                favors.owe(db, other, character, favors.LOAN, START-favors.DUE-60, "a loan")
                favors.hourly(db, START)
        if decided:
            decide(db, character)
        saves.append(db)
    return saves


def owing(character, other, between, coins):
    before, db = favor_saves(character, other, between, coins, decided=False)
    def able(db):
        minute = sim.Clock(db).minute
        kinds = favors.moves(db, character, other, minute) if other in favors.around(db, character) else []
        return ", ".join([*kinds, *(key.split("@")[0] for key in favors.acts(db, character))]) or "nothing"
    result = {"Nothing between them": able(before), "With this between them": able(db)}
    before.close()
    db.close()
    return result
