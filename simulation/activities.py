"""Schedule and finish solo activities in game time."""
import json
from dataclasses import replace
import world
from actions import attempting, celebrating, defending, dining, eating, exploring, food, gathering, grieving, healer, helping, leisure, lost, market, medicine, money, potion, questing, searching, sickness, sleeping, training, visiting, watching, weather, working
from characters.layers import fade
from motivation.utility import choose, pull, regard, score
from . import absence, chapters, apologies, attack, celebrations, companions, distance, favors, fear, goals, happenings, plans, quests, reviews, shortage, shouting, social, theft, visitors
from .clock import Clock, PHYSICAL_INTERVAL
from .consequences import ACTIVITIES, EFFECTS, ERRANDS, SOLO, apply_once, current, feasible, finish, offered, prospect, wait
from .helping import complete, known
from .knowledge import drop, keep, search
from .talking import chat, promise_actions
from .lines import line
from .events import Event, at, called, phrase
from .perception import move, notice, perspective, record, together
from .memory import recall, memory_text

LEAVE_MARGIN = 5


def start(db, kind, actor, place=None, partner=None) -> Event | None:
    return begin(db, kind, perspective(db, actor), place, partner)


def begin(db, kind, view, place, partner=None) -> Event | None:
    actor = view.actor
    if kind not in ACTIVITIES:
        raise ValueError("unknown activity")
    if kind in visiting.JOINT and not partner:
        raise ValueError("this takes two people")
    pending = db.execute("SELECT kind FROM events WHERE actor=? AND done=0", (actor,))
    if any(row[0] in EFFECTS for row in pending):
        raise ValueError("actor already busy")
    clock = Clock(db)
    if place is None:
        place = next((s.place for s in scores_for(db, view) if s.kind == kind), None)
    options = [a for a in offered(view)[kind].propose(view) if a.place == place] if kind in offered(view) else []
    if not options:
        raise ValueError("infeasible activity")
    action = options[0]
    key = f"{kind}:{actor}:{partner}:{view.minute}" if partner else f"{kind}:{actor}:{view.minute}"
    event = Event(key, view.minute + action.duration_minutes, action.kind, actor, action.place, partner)
    db.execute("UPDATE events SET done=1 WHERE actor=? AND done=0 AND kind IN ('idle','react')", (actor,))
    move(db, view, event)
    stock = food.stock(db)
    if kind == "eat" and not food.take(db):
        db.execute("INSERT INTO journal(actor,note) VALUES (?,?)", (actor, f"{actor} found no food at camp."))
        return None
    if kind == "eat":
        shortage.eaten(db, actor, view.minute, view.attributes["hunger"], stock)
    if kind == visiting.TRINKET and not visitors.sell(db, actor):
        db.execute("INSERT INTO journal(actor,note) VALUES (?,?)", (actor, f"{actor} found the trinket already sold."))
        return None
    if kind == "dine" and not money.pay(db, actor):
        raise ValueError("not enough coins")
    if kind == medicine.KIND:
        db.execute("UPDATE characters SET profile=json_set(profile,'$.medicine',json_extract(profile,'$.medicine')-1) WHERE name=?", (actor,))
    if kind == potion.KIND:
        fear.drink(db, view)
    clock.queue.schedule(event)
    plans.started(db, actor, kind, view.minute)
    return event


def autonomous(db):
    return db.execute("SELECT value FROM meta WHERE key='autonomous'").fetchone()[0] == "1"


def options_for(db, view):
    recent = tuple(row[0] for row in db.execute(f"""
        SELECT kind FROM events WHERE actor=? AND done=1 AND kind IN {SOLO}
        ORDER BY minute DESC, seq DESC LIMIT 3
    """, (view.actor,)))
    view = replace(view, attributes={**view.attributes, "injured": known(db, view, "tend"), "sick": known(db, view, "nurse")})
    return [score(view, action, recent) for module in offered(view).values()
            for action in module.propose(view) if action.kind not in visiting.JOINT]


def best(options, location):
    winners = {}
    for item in options:
        old = winners.get(item.kind)
        if not old or (item.total, item.place == location) > (old.total, old.place == location):
            winners[item.kind] = item
    return list(winners.values())


def scores_for(db, view):
    return best(options_for(db, view), view.location)


def choice_cause(scores, kind, options=None, location="camp"):
    if options is None:
        options = scores
    winner = next(s for s in scores if s.kind == kind)
    alone = [replace(s, total=s.total-pull(s.parts)) for s in options]
    preferred = best(alone, location)
    if any(s.kind == kind and s.place != winner.place for s in preferred):
        return "join" if pull(winner.parts) > 0 else "avoid"
    if any(s.kind != kind and s.total >= winner.total for s in scores):
        return "impulse"
    parts = winner.parts
    if kind == searching.KIND:
        return "worried"
    # Would someone else's presence elsewhere, or here, have changed the pick?
    if any(s.total > winner.total - pull(parts) for s in preferred):
        return "join" if pull(parts) > 0 else "avoid"
    if kind in (potion.KIND, market.POTION) and parts.get("fear", 0) > parts.get("wounds", 0):
        return "afraid"
    if parts.get("feelings", 0) >= 3:
        return "feelings"
    if kind in ("rest", "sleep"):
        return "tired"
    if kind in ("eat", "dine"):
        return "hungry"
    return "personality" if parts.get("personality", 0) > parts.get("interest", 0) else "interest"


def own_choice(db, actor, mind):
    """Ask the NPC's own mind. Without a usable answer the scores decide."""
    return mind(db, actor) if mind else None


def social_action(db, view, pick, mind):
    actor, minute = view.actor, view.minute
    action, other, *places = pick["choice"].split("@")
    verb, _, plan = action.partition(":")
    aid = action if verb in helping.AIDS or verb == "ask" else None
    favor = action if verb in favors.MOVES or action == questing.MOVE else None
    invitation = None
    if verb in ("look", "drop"):
        options = promise_actions(db, view)
        if pick["choice"] not in options:
            raise ValueError("No such promise action")
        place = options[pick["choice"]]
        if verb == "drop":
            drop(db, actor, other, plan)
            does = f"let go of the promise to {phrase(plan)} with {other}"
        else:
            search(db, view, other, plan, place)
            does = f"look for {other} " + at(place)
    elif verb == "keep":
        invitation = f"{plan}@{places[0]}"
        does = f"invite {other} to {phrase(plan)} as promised"
    elif verb == "protect":
        event = attack.protect(db, view, other)
        does = f"protect {other}"
        db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("choice:"+actor, json.dumps(
            dict(event_id=event.event_id, reason=pick["thought"], cause="own", say=pick.get("say")))))
    elif verb == fear.BEHIND:
        event = attack.hide_behind(db, view, other) if view.attributes.get("raid") else fear.hide(db, view, other)
        does = f"hide behind {other}"
        if event:
            db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("choice:"+actor, json.dumps(
                dict(event_id=event.event_id, reason=pick["thought"], cause="own", say=pick.get("say")))))
        else:
            does += ", but did not find them"
    elif verb == "gift":
        visitors.give(db, view, other)
        does = f"give {other} a trinket"
    elif verb == shouting.VERB:
        shouting.shout(db, view, other)
        does = f"shout at {other}"
    elif verb == "steal":
        theft.steal(db, view, other)
        does = f"steal from {other}"
    elif verb in favors.ACTS:
        if pick["choice"] not in favors.acts(db, actor):
            raise ValueError("Nothing to settle")
        does = favors.act(db, actor, other, verb, plan, minute, view.location)
    elif action == questing.MOVE:
        does = f"ask {other} to come on a quest"
    elif favor:
        does = dict(errand=f"ask {other} to run an errand", borrow=f"ask {other} for a loan", delay=f"ask {other} for more time to pay", remind=f"ask {other} to pay")[verb]
    elif verb == distance.SPACE:
        favor = verb
        does = f"ask {other} for some distance"
    elif verb == "apologize":
        does = f"apologize to {other}"
    elif verb == "ask":
        does = f"ask {other} for help"
    else:
        does = f"offer {other} help" if aid else f"talk with {other}"
    note = f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d} · {actor} chose to {does} · {pick['thought']}"
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)", (actor, other, note))
    if verb == "protect" or (verb == fear.BEHIND and event):
        return
    if verb in ("look", "drop", "steal", "gift", shouting.VERB, fear.BEHIND, *favors.ACTS) or not talk(db, actor, other, mind, pick["thought"], aid, invitation, apologize=verb == "apologize", favor=favor):
        wait(db, perspective(db, actor), PHYSICAL_INTERVAL)


def carry_out(db, view, pick, mind=None):
    """Do what the NPC decided and keep their reason and words with it."""
    actor, minute = view.actor, view.minute
    kind = pick["kind"]
    if kind == goals.GIVE_UP:
        goals.give_up(db, actor, minute, pick["thought"])
        return choose_next(db, actor, mind)
    if kind in (distance.QUIET, distance.NEAR):
        distance.act(db, actor, pick["choice"], minute, pick["thought"])
        return choose_next(db, actor, mind)
    if kind and kind not in ACTIVITIES:
        return social_action(db, view, pick, mind)
    if pick["kind"]:
        event = start(db, pick["kind"], actor, pick["place"])
        if event is None:
            return wait(db, perspective(db, actor), PHYSICAL_INTERVAL)
        doing = "to " + pick["kind"] + " " + at(pick["place"])
    else:
        event = wait(db, view)
        doing = "to wait"
    choice = dict(event_id=event.event_id, reason=pick["thought"], cause="own", say=pick["say"])
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("choice:"+actor, json.dumps(choice)))
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,NULL,?)",
               (actor, f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d} · {actor} chose {doing} · {pick['thought']}"))


def meal_for_two(db, actor, other, minute):
    """Check the actual stock only once both diners have arrived."""
    for name in (actor, other):
        view = perspective(db, name)
        if view.location != "camp":
            move(db, view, Event(f"meal:{name}:{minute}", minute, "look", name, "camp"))
    if food.stock(db) >= food.PAIR:
        return True
    if autonomous(db):
        for name in (actor, other):
            wait(db, perspective(db, name), PHYSICAL_INTERVAL)
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)",
               (actor, other, f"{actor} and {other} found too little food for two at camp."))
    return False


def talk(db, actor, other, mind, reason, aid=None, invitation=None, review="", apologize=False, favor=None):
    """Chat, then do whatever they agreed on. True if they did."""
    result = chat(db, actor, other, mind, reason, aid, invitation, apologize, favor)
    if not result or not result["plan"]:
        return False
    helper = result["helper"]
    kind, _, place = result["plan"].partition("@")
    if kind == "feed" and not food.take(db):
        return False
    if kind == "buy" and not money.pay(db, helper):
        return False
    joining = "with" if helper else "joining"
    minute = Clock(db).minute
    for name, partner in ((actor, other), (other, actor)):
        if busy := current(db, name):
            why = review if name == actor and review else f"{joining} {partner}"
            finish(db, busy, minute, f"stopped {busy.kind} early · {why}", helping_person=partner if name == helper else None)
    if kind == visiting.JOB and not visitors.claim(db, actor, other, minute):
        db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)", (actor, other, f"{actor} and {other} found the bridge job already taken."))
        for name in (actor, other) if autonomous(db) else ():
            wait(db, perspective(db, name), PHYSICAL_INTERVAL)
        return False
    if kind == "eat" and not meal_for_two(db, actor, other, minute):
        return False
    stamp = f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d}"
    if helper:
        helped = other if helper == actor else actor
        if result["requested"]:
            note = f"{stamp} · {helper} agreed to help {helped}"
        else:
            note = f"{stamp} · {helped} accepted {helper}'s help"
    else:
        note = f"{stamp} · {actor} and {other} agreed to {phrase(kind)} together " + at(place)
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)", (actor, other, note))
    for name, partner in ((actor, other), (other, actor)):
        if helper:
            event = lend(db, kind if name == helper else helping.AIDS[kind], name, partner)
        else:
            event = start(db, kind, name, place, partner)
        own = [line for line in result["lines"] if line["name"] == name][-1]
        why = review + " " + own["thought"] if name == actor and review else own["thought"]
        choice = dict(event_id=event.event_id, reason=why, cause="own", say=own["say"])
        db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("choice:"+name, json.dumps(choice)))
    return True


def lend(db, kind, actor, partner):
    """One side of helping someone. Nothing interrupts it."""
    view = perspective(db, actor)
    event = Event(f"{kind}:{actor}:{partner}:{view.minute}", view.minute + helping.LENGTH.get(kind, helping.MINUTES), kind, actor,
                  healer.PLACE if kind in helping.AWAY else view.location, partner)
    db.execute("UPDATE events SET done=1 WHERE actor=? AND done=0 AND kind IN ('idle','react')", (actor,))
    if kind in helping.AWAY:
        move(db, view, event)
    Clock(db).queue.schedule(event)
    return event


def roll_choice(db, view, scores):
    seed = db.execute("SELECT value FROM meta WHERE key='seed'").fetchone()[0]
    return choose(scores, seed, view.actor, view.minute, view.attributes)


def set_goal(db, actor, mind):
    """Someone without a goal thinks about one. They may decide to have none for now."""
    view = perspective(db, actor)
    if mind is None and goals.stalled(goals.get(db, actor), view.minute):
        goals.give_up(db, actor, view.minute, "no progress for days")
    keys = goals.choosing(db, view)
    if not keys:
        return
    ask = getattr(mind, "aim", None)
    pick = ask(db, actor, keys) if ask else None
    if pick and pick["choice"] == "none":
        return goals.later(db, actor, view.minute)
    # Without a model they take the first that suits them.
    goals.take(db, actor, *((pick["choice"], view.minute, pick["thought"]) if pick else (keys[0], view.minute, "it suits them")))


def set_plan(db, actor, mind):
    """Once a day, they may decide on something for later."""
    view = perspective(db, actor)
    keys = plans.candidates(db, view)
    if not keys:
        return
    ask = getattr(mind, "intend", None)
    pick = ask(db, actor, keys) if ask else None
    if not pick:
        # Without a model, what appeals to them most, at a time that varies.
        appeal = {(s.kind, s.place): s.total for s in options_for(db, view) if s.kind in plans.KINDS}
        kind, place = max(appeal, key=lambda k: (appeal[k], k), default=(None, None))
        fitting = [key for key in keys if key.startswith(f"{kind}@{place}:")]
        pick = dict(choice=fitting[happenings.roll(db, "plan", actor, view.minute) % len(fitting)] if fitting else plans.NONE, thought="it suits them")
    plans.make(db, view, pick["choice"], pick["thought"])


def choose_next(db, actor, mind=None):
    if db.execute("SELECT 1 FROM events WHERE actor=? AND done=0 AND kind!='react'", (actor,)).fetchone():
        return
    if autonomous(db):
        set_goal(db, actor, mind)
        set_plan(db, actor, mind)
    view = perspective(db, actor)
    if pick := own_choice(db, actor, mind):
        return carry_out(db, view, pick, mind)
    options = options_for(db, view)
    scores = best(options, view.location)
    if mind is None and autonomous(db):
        distance.settle(db, view)
        view = perspective(db, actor)
        options = options_for(db, view)
        scores = best(options, view.location)
        scores += social.scores(db, view)
    kind, impulses = roll_choice(db, view, scores)
    if kind and "@" in kind:
        return carry_out(db, view, social.pick(view, kind), social)
    if kind is None:
        wait(db, view)
        return

    winner = next(s for s in scores if s.kind == kind)
    cause = choice_cause(scores, kind, options, view.location)
    start_choice(db, view, winner, scores, impulses, cause)


def start_choice(db, view, winner, scores, impulses, cause, review=""):
    actor, minute = view.actor, view.minute
    event = begin(db, winner.kind, view, winner.place)
    if event is None:
        return wait(db, perspective(db, actor), PHYSICAL_INTERVAL)

    def label(item):
        return item.kind + " at the inn" if item.place == "inn" else item.kind

    details = []
    for item in sorted(scores, key=lambda s: -s.total):
        detail = f"{label(item)} {item.total}"
        extras = []
        if "feelings" in item.parts:
            extras.append(f"{item.parts['feelings']:+d} feelings")
        if "company" in item.parts:
            extras.append(f"{item.parts['company']:+d} company")
        if item.kind in impulses:
            extras.append(f"{impulses[item.kind]:+d} impulse")
        if extras:
            detail += " (" + ", ".join(extras) + ")"
        details.append(detail)
    reason = label(winner) + " · " + ", ".join(details)
    if review:
        reason = review + " " + reason
    choice = json.dumps(dict(event_id=event.event_id, reason=reason, cause=cause))
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("choice:"+actor, choice))
    day, time = divmod(minute, 1440)
    note = f"Day {day+1} {time//60:02d}:{time%60:02d} · {actor} chose {reason}"
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,NULL,?)", (actor, note))


def set_auto(db, on, mind=None):
    db.execute("UPDATE meta SET value=? WHERE key='autonomous'", (str(int(on)),))
    if on:
        for actor, in db.execute("SELECT name FROM characters ORDER BY rowid"):
            choose_next(db, actor, mind)
    else:
        db.execute("UPDATE events SET done=1 WHERE kind IN ('idle','react') AND done=0")


def review_choice(db, view, busy, reason):
    able = prospect(db, view.actor)
    options = options_for(db, able)
    staying = next((s.total for s in options_for(db, view)
                    if s.kind == busy.kind and s.place == view.location), 0)
    started = int(busy.event_id.rsplit(":", 1)[1])
    progress = (view.minute-started) / (busy.minute-started)
    margin = LEAVE_MARGIN + round(24 * progress**2)
    # Only a change that affects this character's own plans is a reason to do something else alone.
    choices = []
    if reason["kind"] == "resent":
        choices = best([s for s in options if s.place != view.location], view.location)
    elif reason["person"] == view.actor:
        choices = best([s for s in options if s.kind != busy.kind], view.location)
    for item in social.scores(db, able):
        verb, _, person = item.kind.partition("@")
        if verb == distance.SPACE and person == reason["person"]:
            choices.append(item)
        elif reason["kind"] != "resent":
            if (person == reason["person"] and verb in ("talk", "apologize", *helping.AIDS)
                    or reason["person"] == view.actor and verb.startswith(("ask:", "errand:"))):
                choices.append(item)
    alternatives = [s for s in choices if s.total >= staying + margin]
    kind, impulses = roll_choice(db, view, alternatives)
    if not kind:
        return None
    if "@" in kind:
        return social.pick(view, kind)
    winner = next(s for s in choices if s.kind == kind)
    return dict(choice=kind+"@"+winner.place, winner=winner, scores=choices, impulses=impulses)


def review_reason(db, event, view):
    reason = reviews.get(db, "review:"+view.actor)
    here = [m.subject for m in view.memories if m.place == view.location]
    if reason.get("event_id") != event.event_id:  # Earlier saves only reviewed resented arrivals.
        for name in here:
            if regard(view.relationships[name]) <= -60:
                reason = dict(kind="resent", person=name, fact=f"{name} just arrived.", event_id=event.event_id)
                reviews.put(db, "review:"+view.actor, reason)
                return reason
        return None
    if reason["kind"] not in ("rescued", "betrayed", "struck") and reason["person"] not in [view.actor, *here]:
        return None
    if reason["kind"] == "resent" and regard(view.relationships[reason["person"]]) > -60 and reason["person"] not in view.attributes.get("distance", ()):
        return None
    return reason


def react(db, event, mind=None):
    busy = current(db, event.actor)
    minute = Clock(db).minute
    reason = None
    if autonomous(db) and busy and reviews.eligible(busy.kind, busy.minute-minute):
        view = perspective(db, event.actor)
        reason = review_reason(db, event, view)
    ready = reason and reviews.remember(db, event.actor, reason, minute)
    pick = own_choice(db, event.actor, mind) if ready else None
    db.execute("UPDATE events SET done=1 WHERE event_id=?", (event.event_id,))
    if not ready:
        return
    if not pick:
        pick = review_choice(db, view, busy, reason)
        mind = social
    if not pick or pick["choice"] == "stay":
        return
    fact = reason["fact"]
    kind, _, other = pick["choice"].partition("@")
    if kind == "apologize":
        talk(db, view.actor, other, mind, pick["thought"], apologize=True)
        return
    if kind.partition(":")[0] in (*favors.MOVES, distance.SPACE) or kind == questing.MOVE:
        talk(db, view.actor, other, mind, pick["thought"], favor=kind)
        return
    if kind == "talk" or kind in helping.AIDS or kind.startswith("ask:"):
        talk(db, view.actor, other, mind, pick["thought"], kind if kind != "talk" else None, review=fact)
        return
    place = called(view.location)
    avoiding = reason["kind"] == "resent"
    why = "avoiding " + reason["person"] if avoiding else fact
    target = pick["choice"].rpartition("@")[2]
    ended = "stopped " + busy.kind if target == view.location else "left " + place
    finish(db, busy, minute, f"{ended} early · {why}", helping_person=other if kind in helping.AIDS else None)
    if avoiding:
        record(db, Event(event.event_id+":avoid", minute, "avoided", view.actor, view.location, reason["person"]))
    if "winner" in pick:
        winner = pick["winner"]
        cause = "avoid" if avoiding else choice_cause(pick["scores"], winner.kind)
        start_choice(db, perspective(db, view.actor), winner, pick["scores"], pick["impulses"], cause, why)
    else:
        carry_out(db, view, dict(pick, thought=fact+" "+pick["thought"]), mind)


def advance_to_event(db, clock, until):
    """An hourly change can schedule a review before the next queued event."""
    while True:
        boundary = (clock.minute//60 + 1)*60
        due = clock.advance_to(min(until, boundary) if type(until) is int else until)
        after = clock.minute
        if after == boundary:
            sleepers = {name for name, in db.execute("SELECT actor FROM events WHERE kind='sleep' AND done=0")}
            resting = {name for name, in db.execute("SELECT actor FROM events WHERE kind='rest' AND done=0")}
            stormy = weather.now(db).get("phase") == "storm"
            for name, node in world.load(db).nodes.items():
                previous = node.copy()
                fade(node, after-60, after)
                fear.hungry(db, name, previous, node, after)
                food.hourly(db, name, node, name in sleepers)
                if name not in sleepers:
                    sleeping.hourly(node)
                if node["location"] == lost.PLACE:
                    lost.hourly(node, stormy)
                grieving.hourly(node, after)
                well = sickness.hourly(node, name in sleepers, name in resting)
                db.execute("UPDATE characters SET profile=? WHERE name=?", (json.dumps(node), name))
                if well:
                    happenings.recover(db, name, after)
                reviews.changed(db, name, previous, node)
            if after % 1440 == 0:
                apologies.heal(db)
            for name, person in absence.hourly(db, after, sleepers):
                reviews.schedule(db, name, "absent", name, f"You have not seen {person} for hours.")
            favors.hourly(db, after)
            distance.hourly(db, after)
            happenings.spread(db, after)
            happenings.daily(db, after)
        if due or after == until:
            return due


def advance(db, until, mind=None) -> tuple[Event, ...]:
    if db.in_transaction:
        raise ValueError("advance requires an idle connection")
    clock = Clock(db)
    finished = []
    while True:
        with db:
            db.execute("BEGIN IMMEDIATE")
            due = advance_to_event(db, clock, until)
            if not due:
                return tuple(finished)
            if due[0].kind == "react":
                react(db, due[0], mind)
            elif due[0].kind == "moment":
                db.execute("UPDATE events SET done=1 WHERE event_id=?", (due[0].event_id,))
                quests.moment(db, due[0].minute, mind)
            elif due[0].kind == "muster":
                db.execute("UPDATE events SET done=1 WHERE event_id=?", (due[0].event_id,))
                quests.muster(db, due[0].minute, mind)
            elif due[0].actor == happenings.WORLD:
                for name in happenings.happen(db, due[0], mind):
                    if autonomous(db):
                        choose_next(db, name, mind)
            elif (stock := food.stock(db)) is not None and apply_once(db, due[0]):
                event, freed = due[0], ()
                if event.kind in ACTIVITIES:
                    if event.kind != "sleep":
                        together(db, event)
                    keep(db, event)
                    if event.kind == visiting.MEET:
                        visitors.met(db, event)
                    if event.kind == celebrating.KIND:
                        celebrations.attended(db, event)
                    if event.kind == visiting.JOB:
                        visitors.worked(db, event)
                    if event.kind == defending.PREPARE:
                        happenings.strengthen(db)
                    if event.kind in (searching.KIND, exploring.KIND):
                        freed = happenings.look_around(db, event)
                    elif event.kind == lost.HOME:
                        happenings.try_home(db, event)
                    if event.kind in ERRANDS or event.kind == attempting.KIND and event.location in weather.PARTS:
                        arrival = replace(event, event_id=event.event_id+":return", location="camp")
                        move(db, perspective(db, event.actor), arrival)
                        shortage.brought(db, event.actor, event.minute, stock, food.stock(db))
                elif event.kind == questing.KIND:
                    quests.resolve(db, event.minute)
                    move(db, perspective(db, event.actor), replace(event, event_id=event.event_id+":return", location="camp"))
                elif event.kind in helping.AIDS:
                    complete(db, event)
                if event.kind in helping.AWAY:
                    move(db, perspective(db, event.actor), replace(event, event_id=event.event_id+":return", location="camp"))
                if event.kind == fear.BEHIND:
                    fear.hid(db, event)
                goals.finished(db, event)
                notice(db, event.actor)
                theft.notice(db, event.actor, event.minute)
                attack.notice(db, event.actor, event.minute)
                visitors.notice(db, event.actor, event.minute)
                celebrations.notice(db, event.actor, event.minute)
                if event.kind != "idle":
                    finished.append(event)
                if autonomous(db):
                    for name in (event.actor, *freed):
                        choose_next(db, name, mind)


def overview(db) -> dict:
    from . import references
    if not db.in_transaction:
        with db:
            db.execute("BEGIN")
            return overview(db)

    minute = Clock(db).minute
    graph = world.load(db)
    pending = db.execute("""
        SELECT actor, kind, event_id, minute, target FROM events WHERE done=0 ORDER BY minute, seq
    """).fetchall()
    busy = {actor: dict(kind=kind, started=int(event_id.rsplit(":", 1)[1]), ends=end, target=target)
            for actor, kind, event_id, end, target in pending if kind in EFFECTS}
    choices = {key[7:]: json.loads(value) for key, value in
               db.execute("SELECT key,value FROM meta WHERE key GLOB 'choice:*'")}
    current = {}
    reasons = {}
    chatting = {}
    for actor, kind, event_id, *_ in pending:
        choice = choices.get(actor, {})
        if choice.get("event_id") == event_id and choice.get("say"):
            reasons[actor], current[actor] = choice["reason"], choice["say"]
        elif kind in ACTIVITIES or kind == fear.BEHIND:
            cause = None
            if choice.get("event_id") == event_id:
                reasons[actor] = choice["reason"]
                cause = choice.get("cause")
            current[actor] = line(actor, kind, cause, event_id)
    for key, value in db.execute("SELECT key,value FROM meta WHERE key GLOB 'talk:*'"):
        bubble = json.loads(value)
        if minute-bubble["minute"] < 10:
            current[key[5:]] = bubble["say"]
            # Saves from before this was kept do not say with whom.
            chatting[key[5:]] = bubble.get("other") or True
            if "reason" in bubble:
                reasons[key[5:]] = bubble["reason"]
    fields = ("coins", "bandages", "medicine", "potions", "illness", "grief", "fear", "hunger", "fatigue", "energy", "sleepiness", "stress", "pain", "confidence",
              "motivation", "health", "mood")
    characters = []
    for name, attrs in graph.nodes.items():
        view = perspective(db, name)
        options = [] if name in busy else [s.kind for s in scores_for(db, view)]
        speech = current.get(name) or line(name, "idle", None, f"{name}:{minute // 1440 + 1}")
        characters.append(dict(name=name, line=speech, location=view.location,
                               memories=[memory_text(name, e) for e in recall(db, name, minute, 3)],
                               activity=busy.get(name), chatting=chatting.get(name), options=options,
                               blocked=dict(sleep=sleeping.blocked(view), train=training.blocked(view), eat=eating.blocked(view), gather=gathering.blocked(view),
                                            work=working.blocked(view), mine=ACTIVITIES["mine"].blocked(view), dine=dining.blocked(view),
                                            **{k: ACTIVITIES[k].blocked(view) for k in (*market.GOODS, medicine.KIND, potion.KIND, healer.KIND, searching.KIND, watching.KIND, defending.PREPARE, visiting.TRINKET, visiting.JOB, celebrating.KIND, exploring.KIND, attempting.KIND, *leisure.KINDS)}) if view.location != lost.PLACE else
                               dict.fromkeys(ACTIVITIES, "Lost deep in the forest"),
                               reason=reasons.get(name), plan=(plans.current(db, name, minute) or {}).get("text"), favorites=companions.favorites(db, name, minute), quest=quests.card(db, name, minute),
                               **{key: attrs[key] for key in fields}))
    journal = db.execute("SELECT note FROM journal ORDER BY id DESC LIMIT 25")
    return dict(minute=minute, dark=sleeping.dark(minute), food=food.stock(db), characters=characters, autonomous=autonomous(db),
                changes=chapters.world(db, minute), market={market.GOODS[k]: n for k, n in market.stock(db, minute).items()}, weather=weather.now(db).get("phase"), traveler=bool(visitors.get(db, "traveler")), festival=visitors.get(db, "festival").get("start"), job=bool(visitors.get(db, "job")), quest=quests.overview(db, minute), attack=attack.now(db).get("phase"), foe=attack.now(db).get("foe"), driven_off=(over := attack.aftermath(db)).get("won") and over["minute"] or None, theft=happenings.about(db), thieves=happenings.thieves(db), shortage=bool(shortage.now(db)), food_price=market.price(db, market.FOOD), missing=absence.missing(db).get("name"),
                events=happenings.random_events(db), post=references.status(db, minute),
                next=next((end for _, kind, _, end, _ in pending if kind in EFFECTS), None),
                journal=[row[0] for row in journal])
