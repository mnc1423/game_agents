"""What lasts after a quest, and who saw or heard about it."""
from actions import food, market, visiting, weather, working
from actions.questing import CHAPTERS, STORIES
from . import attack, quests, visitors
from .events import Observation
from .memory import DAY

PAST = dict(road="patrolled the old road", hideout="found the bandits' hideout", wagon="guarded the traders' wagon",
            ruins="found the lost child", relic="brought back the stone from the ruins", vault="sealed the vault",
            mine="drove the wolves out of the old mine", tunnel="drained the flooded tunnel", rescue="rescued the trapped miners")
TITLES = dict(road="the old road", ruins="the ruins", mine="the old mine")
DURATION = dict(delivery=3*DAY, shifts=4*DAY)
# How a letter of reproach feels. Nobody died, so it is no grief.
REPROACH = dict(mood=-12, sadness=15, stress=12, self_esteem=-6)


def ended(db, minute, state, members, won):
    from . import happenings, reviews
    from .celebrations import shift
    from .perception import asleep, save
    kind = state["kind"]
    story, path = next((k, path) for k, path in STORIES.items() if kind in path)
    step = path.index(kind) + int(won)
    stories = quests.get(db, "stories")
    key = f"chapter:{state['id']}:{kind}"
    result = PAST[kind] if won else "could not " + CHAPTERS[kind].aim
    fact = f"{quests.names(members)} {result} on day {minute//DAY+1}"
    last = dict(step=step, key=key, fact=fact, retry=0 if won else minute+2*DAY)
    if step < len(path):
        last["next"] = path[step]
    else:
        quests.note(db, minute, f"The story of {TITLES[story]} is complete.")
    stories[story] = last
    quests.put(db, stories, "stories")
    for name in members:
        save(db, name, Observation(key, minute, "self", "chapter", "", "", CHAPTERS[kind].place, fact))
    if story == "ruins":
        if not won:
            awake = [n for n in members if not asleep(db, n)]
            if awake:
                name = awake[happenings.roll(db, "family", minute) % len(awake)]
                quests.put(db, dict(name=name, minute=minute), "family_letter")
                save(db, name, Observation(f"reproach:{minute}", minute, "self", "reproach", name, None, "",
                                           f"{name} got a letter from the child's family, who had counted on the party and are still waiting for help at the ruins"))
                for feeling, change in REPROACH.items():
                    shift(db, name, feeling, change)
                reviews.schedule(db, name, "letter", name, "You have just received a letter of reproach.")
                quests.note(db, minute, f"{name} received a letter from the child's family.")
        elif not (visitors.get(db, "traveler") or attack.now(db) or weather.now(db).get("phase") == "storm"):
            happenings.arrive(db, minute, family=True)
            for name in members:
                db.execute("UPDATE characters SET profile=json_set(profile,'$.bandages',min(?,json_extract(profile,'$.bandages')+1)) WHERE name=?", (market.MOST, name))
                food.store(db, 1)
                save(db, name, Observation(f"thanks:{minute}", minute, "self", "thanks", "", "", visiting.INN,
                                           "a traveler brought food for camp and bandages for the party from the child's family in thanks"))
            quests.note(db, minute, "A traveler brought food and bandages from the child's family in thanks.")
        return
    if not won:
        if not attack.now(db) and not quests.get(db, "pursuit"):
            due = minute + DAY + happenings.roll(db, "pursuit", minute) % (DAY+1)
            quests.put(db, dict(due=due, story=story, fact=fact), "pursuit")
            happenings.queue(db, "pursuit", due)
        return
    if story == "road":
        quests.put(db, minute + DURATION["delivery"], "deliveries")
        quests.put(db, fact, "traders")
        quests.note(db, minute, "Traders brought extra goods to the market for three days.")
    else:
        quests.put(db, minute + DURATION["shifts"], "shifts")
        quests.note(db, minute, "The old mine opened for four days of paid work.")
    for name in happenings.people(db):
        quests.notice(db, name, minute)


def pursuit(db, minute):
    from . import absence, happenings
    pending = quests.get(db, "pursuit")
    if pending.get("due") != minute:
        return
    quests.put(db, None, "pursuit")
    if attack.now(db) or absence.missing(db) or weather.now(db) or visitors.get(db, "traveler"):
        return
    road = pending["story"] == "road"
    why = "Bandits grew bolder on the old road" if road else "Wolves followed the party home from the old mine"
    happenings.approach(db, minute, "bandits" if road else "wolves", f". {why} after {pending['fact']}")


def notice(db, name, minute, place):
    from .perception import save
    if place == visiting.INN and (until := quests.get(db, "shifts")) and minute < until:
        save(db, name, Observation(f"shifts:{until}", minute, "seen", "shifts", "", "", place,
                                   f"the old mine is open for work at {working.SHIFT} coins a shift until day {until//DAY+1} at {until//60%24:02d}:{until%60:02d}"))
    if place == market.PLACE and minute < (until := market.deliveries(db)):
        fact = f"traders brought extra goods to the market after {quests.get(db, 'traders')}"
        if save(db, name, Observation(f"delivery:{until}", minute, "seen", "delivery", "", "", place, fact)):
            db.executemany("DELETE FROM observations WHERE observer=? AND event_id=?",
                           [(name, market.sold_out(k, minute)) for k, n in market.stock(db, minute).items() if n])


def known(db, actor, minute):
    found = {}
    for kind, key in db.execute("SELECT kind,event_id FROM observations WHERE observer=? AND kind IN ('shifts','delivery') AND minute>?",
                                (actor, minute-4*DAY)):
        until = int(key.split(":")[1])
        if until > minute:
            key = "mine" if kind == "shifts" else "delivery"
            found[key] = max(found.get(key, 0), until)
    return found


def notes(db, actor, minute):
    lines = []
    for kind, source, when, fact, key in db.execute("""SELECT kind,source,minute,fact,event_id FROM observations WHERE observer=?
            AND kind IN ('chapter','shifts','delivery','thanks','reproach') ORDER BY minute DESC,id DESC LIMIT 12""", (actor,)):
        if kind in DURATION and minute >= int(key.split(":")[1]):
            continue
        if (kind in ("chapter", "reproach") and minute-when >= 4*DAY) or (kind == "thanks" and minute-when >= visiting.STAYS):
            continue
        prefix = "You heard that " if source.startswith("told:") else ""
        fact = fact.replace(actor, "you")
        lines.append((prefix + fact if prefix else fact[0].upper()+fact[1:]) + ".")
    return lines


def world(db, minute):
    stories = quests.get(db, "stories")
    lines = []
    for story, path in STORIES.items():
        last = stories.get(story, {})
        step = last.get("step", 0)
        text = "complete" if step == len(path) else f"chapter {step+1} of 3 · {CHAPTERS[path[step]].aim}"
        if last.get("retry", 0) > minute:
            text += f" · available again in {(last['retry']-minute+59)//60} hours"
        lines.append(f"{TITLES[story].capitalize()} · {text}")
    if letter := quests.get(db, "family_letter"):
        if minute-letter["minute"] < 4*DAY:
            lines.append(f"{letter['name']} got a letter of reproach from the child's family")
    guest = visitors.get(db, "traveler")
    if guest.get("family"):
        hours = (guest["id"] + visiting.STAYS-minute+59)//60
        lines.append(f"The family's traveler is at the inn · {hours} hour{'s'*(hours != 1)} left")
    for until, what in ((market.deliveries(db), "Extra market goods"), (quests.get(db, "shifts"), "Mine shifts at 12 coins"),
                        (quests.get(db, "pursuit").get("due"), "Tracks expected")):
        if until and until > minute:
            hours = (until-minute+59)//60
            lines.append(f"{what} · {hours} hour{'s'*(hours != 1)} left")
    return lines
