"""A quest from the notice at the inn to the way home: who hears of it, who agrees to come, who sets out and what comes of it."""
from contextlib import contextmanager
import json

import world
from actions import food, lost, money, strain, weather
from actions.questing import EXTRA, DANGER, KIND, LEAST, LEAVES, MINUTES, SCENES, MOST, MOVE, NOTICE, OPEN, INN, CHAPTERS, STORIES, blocked, odds
from motivation.utility import regard
from . import fear
from .events import Event, Observation
from .memory import DAY

REPLIES = ("accept:quest", "more:quest", "refuse:quest")
TERMS = ("accept:terms", "refuse:terms")
GO, STAY = "go", "stay"


def get(db, key="quest"):
    row = db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else {}


def put(db, value, key="quest"):
    if value:
        db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, json.dumps(value)))
    else:
        db.execute("DELETE FROM meta WHERE key=?", (key,))


def party(db):
    return get(db, "party")


def note(db, minute, text, actor="world", other=None):
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)", (actor, other, f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d} · {text}"))


# --- The notice ---

def post(db, minute, kind=None):
    from .happenings import people, queue, roll
    stories = get(db, "stories")
    if all(stories.get(k, {}).get("step") == len(v) for k, v in STORIES.items()):
        stories = {}
        put(db, None, "stories")
    ready = [k for k, chapters in STORIES.items() if stories.get(k, {}).get("step", 0) < len(chapters)
             and stories.get(k, {}).get("retry", 0) <= minute and (not kind or kind == k)]
    if not ready:
        return False
    put(db, None, "innkeeper")
    story = ready[roll(db, "quest", minute) % len(ready)]
    kind = STORIES[story][stories.get(story, {}).get("step", 0)]
    put(db, dict(id=minute, kind=kind, phase="open", asked={}))
    queue(db, "unposted", minute + OPEN)
    quest = CHAPTERS[kind]
    note(db, minute, f"A notice went up at the inn: {quest.pay} coins to {quest.aim}. Danger: {DANGER[quest.danger]}." + before(db, kind))
    for name in people(db):
        notice(db, name, minute)


def before(db, kind, actor=None):
    last = get(db, "stories").get(next(k for k, path in STORIES.items() if kind in path), {})
    if last.get("next") != kind:
        return ""
    if actor and not db.execute("SELECT 1 FROM observations WHERE observer=? AND event_id=?", (actor, last["key"])).fetchone():
        return ""
    return " " + last["fact"] + "."


def key_of(quest):
    return f"quest:{quest['id']}:{quest['kind']}"


def notice(db, name, minute):
    """Whoever is awake at the inn reads the notice, or sees that it is gone."""
    from actions import market
    from . import chapters, reviews
    from .perception import asleep, save
    place, = db.execute("SELECT json_extract(profile,'$.location') FROM characters WHERE name=?", (name,)).fetchone()
    if place not in (INN, market.PLACE) or asleep(db, name):
        return
    chapters.notice(db, name, minute, place)
    if place != INN:
        return
    now = get(db)
    if now.get("phase") == "open":
        quest = CHAPTERS[now["kind"]]
        if save(db, name, Observation(key_of(now), minute, "seen", "quest", "", "", INN, f"a notice at the inn offered {quest.pay} coins to a party that would {quest.aim}" + before(db, now["kind"], name).rstrip("."))):
            reviews.schedule(db, name, "quest", name, "You noticed a quest on the wall of the inn.")
    if (key := offer(db, name, minute)) and (now.get("phase") != "open" or key != key_of(now)):
        gone(db, name, key, minute)


def gone(db, name, key, minute):
    from .perception import save
    save(db, name, Observation(key.replace("quest:", "questgone:"), minute, "seen", "questgone", "", "", INN, "the quest at the inn was already taken or over"))


def offer(db, actor, minute):
    """The quest this NPC believes is still open."""
    row = db.execute("SELECT event_id FROM observations WHERE observer=? AND kind='quest' AND minute>? ORDER BY minute DESC,id DESC LIMIT 1", (actor, minute-OPEN)).fetchone()
    if row and int(row[0].split(":")[1]) + OPEN > minute and not db.execute(
            "SELECT 1 FROM observations WHERE observer=? AND event_id=?", (actor, row[0].replace("quest:", "questgone:"))).fetchone():
        return row[0]


# --- Forming a party ---

def departure(quest, minute):
    """The next morning that leaves time to ask around. None if the notice will be gone by then."""
    day = minute - minute % DAY + LEAVES
    morning = day if day-minute >= NOTICE else day + DAY
    return morning if morning < quest["id"] + OPEN else None


def can_ask(db, speaker, listener, minute):
    quest, group = get(db), party(db)
    if quest.get("phase") != "open" or offer(db, speaker, minute) != key_of(quest):
        return False
    # Nobody who has just turned it down starts asking around for it.
    if not group and minute - quest["asked"].get(speaker, -DAY) < DAY:
        return False
    if group and (group["leader"] != speaker or listener in group["members"] or len(group["members"]) >= MOST or group["leaves"]-minute < NOTICE):
        return False
    return (group or departure(quest, minute)) and minute - quest["asked"].get(listener, -DAY) >= DAY


def share(group, name, members=None):
    """An equal part, after what some were promised on top."""
    pay = CHAPTERS[group["kind"]].pay + group.get("bonus", 0)
    members = members or list(group["members"])
    extra = {n: group["members"].get(n, 0) for n in members}
    return (pay - sum(extra.values())) // len(members) + extra.get(name, 0)


def group_for(db, leader, minute):
    """The party as it is, or as it would be with its first member."""
    quest = get(db)
    return party(db) or dict(quest=quest["id"], kind=quest["kind"], leader=leader, leaves=departure(quest, minute), members={leader: 0}, dropped=[])


def objections(db, name, group):
    """People in the party this NPC wants to keep away from."""
    from .distance import active
    return [n for n in group["members"] if n != group["leader"] and n in active(db, name)]


def replies(db, speaker, leader, minute):
    group = group_for(db, leader, minute)
    return [*REPLIES, *("without:"+n for n in objections(db, speaker, group))]


@contextmanager
def terms(db, wish):
    """While the leader thinks about a condition, the save holds what it was."""
    if wish:
        put(db, wish, "terms")
    try:
        yield
    finally:
        if wish:
            put(db, None, "terms")


def settle(db, leader, other, reply, answer, minute, place):
    """What came of an invitation. Return what each will remember, as (leader, other)."""
    from .happenings import queue
    from .invites import close
    from .perception import record
    quest, group = get(db), group_for(db, leader, minute)
    quest["asked"][other] = minute
    aim = CHAPTERS[quest["kind"]].aim
    if reply == "refuse:quest" or answer == "refuse:terms":
        put(db, quest)
        note(db, minute, f"{other} would not go on the quest with {leader}", other, leader)
        if answer:
            return f"You did not agree to what {other} wanted, so they will not come to {aim}.", f"{leader} did not agree to what you wanted, so you will not go to {aim}."
        return f"{other} does not want to come to {aim}.", f"You told {leader} that you will not come to {aim}."
    if not party(db):
        close(quest)
        queue(db, "muster", group["leaves"])
    put(db, quest)
    verb, _, wish = reply.partition(":")
    group["members"][other] = EXTRA if verb == "more" else 0
    if verb == "without":
        group["members"].pop(wish, None)
        group["dropped"].append(wish)
    put(db, group, "party")
    also = f", for {money.count(EXTRA)} more than an equal share" if verb == "more" else f", but only without {wish}" if verb == "without" else ""
    note(db, minute, f"{other} agreed to go on the quest with {leader}{also}", other, leader)
    return f"{other} agreed to come with you to {aim}{also}.", f"You agreed to go with {leader} to {aim}{also}."


# --- Setting out ---

def unable(db, name):
    from .helping import occupied, profile
    from .perception import asleep
    a = profile(db, name)
    if asleep(db, name):
        return "asleep"
    if a["location"] == lost.PLACE:
        return "nowhere to be found"
    return blocked(a) or ("busy helping someone" if name in occupied(db) else None)


def disband(db, minute, why):
    put(db, None, "party")
    note(db, minute, f"The party did not set out: {why}")


def muster(db, minute, mind=None):
    """Everyone hears who is coming, and says whether they still are. Whoever stays changes the party, so the others are asked again."""
    from . import attack, favors, social
    from .consequences import current, finish
    from .perception import move, perspective
    from .happenings import queue
    group, quest = party(db), get(db)
    if not group or group["leaves"] != minute:
        return
    if quest.get("phase") != "open" or quest["id"] != group["quest"]:
        return disband(db, minute, "the quest was over")
    if weather.now(db).get("phase") == "storm" or attack.now(db).get("phase") == "raid":
        why = "a storm was raging" if weather.now(db).get("phase") == "storm" else "the camp was under attack"
        if not (later := departure(quest, minute)):
            return disband(db, minute, why)
        put(db, group | dict(leaves=later), "party")
        note(db, minute, f"The party waits another day, because {why}")
        return queue(db, "muster", later)
    kept_back = {n: why for n in group["members"] if (why := unable(db, n))}
    coming, stayed = [n for n in group["members"] if n not in kept_back], {}
    agreed = {}
    while len(coming) >= LEAST:
        name = next((n for n in coming if agreed.get(n) != coming), None)
        if not name:
            break
        ask = getattr(mind, "muster", None)
        pick = (ask(db, name, list(coming), kept_back | stayed) if ask else None) or social.muster(db, name, coming, group)
        if pick["choice"] == GO:
            agreed[name] = list(coming)
        else:
            stayed[name] = "changed their mind"
            coming.remove(name)
            note(db, minute, f"{name} stayed behind · {pick['thought']}", name)
    for name in stayed:
        for other in coming:
            favors.remember(db, "pulled", name, other, minute, "camp")
            favors.warm(db, other, name, trust=-4)
    missing = ", ".join(f"{n} {'was ' if n in kept_back else ''}{why}" for n, why in (kept_back | stayed).items())
    if len(coming) < LEAST:
        return disband(db, minute, missing)
    if group["leader"]:
        for name in group["dropped"]:
            favors.remember(db, "leftbehind", group["leader"], name, minute, "camp")
    place = CHAPTERS[quest["kind"]].place
    for name in coming:
        if busy := current(db, name):
            finish(db, busy, minute, f"stopped {busy.kind} early · setting out on a quest")
        db.execute("UPDATE events SET done=1 WHERE actor=? AND done=0", (name,))
        event = Event(f"{KIND}:{name}:{minute}", minute+MINUTES, KIND, name, place)
        move(db, perspective(db, name), event)
        from .clock import Clock
        Clock(db).queue.schedule(event)
    put(db, group | dict(members={n: group["members"][n] for n in coming}), "party")
    queue(db, "moment", minute + MINUTES//2)
    put(db, quest | dict(phase="out"))
    note(db, minute, f"{names(coming)} set out to {CHAPTERS[quest['kind']].aim}" + (f". Not with them: {missing}" if missing else ""))


# --- Halfway ---

def options(actor, members):
    return {"press": "press on. Success is more likely and you risk a worse wound",
            "careful": "go carefully. You risk less injury and success is a little less likely",
            **{"protect@"+n: f"protect {n}. You take part of any wound {n} would suffer if they go on" for n in members if n != actor},
            "back": f"turn back. You get home safely without pay. At least {LEAST} people must stay for the quest to continue"}


def action(choice):
    verb, _, other = choice.partition("@")
    return "chose to protect "+other if other else dict(press="pressed on", careful="went carefully", back="turned back")[verb]


def moment(db, minute, mind=None):
    from . import social
    from .happenings import roll
    from .perception import save
    group = party(db)
    if get(db).get("phase") != "out" or "moment" in group or minute != group["leaves"] + MINUTES//2:
        return
    scenes = SCENES[group["kind"]]
    order = sorted(group["members"], key=lambda n: roll(db, "order", minute, n))
    scene = scenes[roll(db, "moment", minute) % len(scenes)].format(name=order[0])
    note(db, minute, f"Halfway through the quest: {scene}")
    choices = {}
    ask = getattr(mind, "moment", None)
    for name in order:
        offered = options(name, order)
        pick = ask(db, name, scene, choices.copy(), offered) if ask else None
        if not pick or pick.get("choice") not in offered or not pick.get("thought"):
            pick = social.moment(db, name, offered)
        choices[name] = pick["choice"]
        note(db, minute, f"{name} {action(choices[name])} · {pick['thought']}", name)
    put(db, group | dict(moment=scene, choices=choices), "party")
    back = [n for n in order if choices[n] == "back"]
    for name in order:
        if name in back:
            continue
        for other in back:
            save(db, name, Observation(f"back:{minute}:{other}", minute, "self", "turned", other, name,
                                       CHAPTERS[group["kind"]].place, f"{other} turned back halfway through the quest. {scene.rstrip('.')}"))
    if len(order)-len(back) < LEAST:
        note(db, minute, "Too few people remained. The party headed home without pay.")


def wounds(db, state, members, hurt, choices):
    from .happenings import roll
    changes = {"press": 5, "careful": -6}
    wounds = {n: max(0, hurt - roll(db, "wound", state["id"], n) % 8 + changes.get(choices.get(n), 0)) for n in members}
    result = wounds.copy()
    # Split the original wounds, even when two people protect each other.
    for target in members:
        guards = [n for n in members if choices.get(n) == "protect@"+target]
        part = wounds[target] // (1 + len(guards))
        for name in guards:
            result[target] -= part
            result[name] += part
    return result


# --- What comes of it ---

def resolve(db, minute):
    """Decide the outcome once, for everyone who went."""
    from . import attack, chapters
    from .happenings import roll
    from .helping import profile
    from .perception import save
    group, state = party(db), get(db)
    if state.get("phase") != "out":
        return
    quest, choices = CHAPTERS[state["kind"]], group.get("choices", {})
    members = [n for n in group["members"] if choices.get(n) != "back"]
    for name in group["members"]:
        if key := offer(db, name, minute):
            gone(db, name, key, minute)
    put(db, None)
    put(db, None, "party")
    if len(members) < LEAST:
        chapters.ended(db, minute, state, list(group["members"]), False)
        return
    chance = odds([profile(db, n) for n in members], quest)
    if choices and 0 < chance < 100:
        bonus = sum({"press": 6, "careful": -4}.get(choices[n], 0) for n in members)
        chance = max(1, min(99, chance + bonus))
    won = roll(db, "outcome", state["id"], minute) % 100 < chance
    kind = "success" if won else "failure"
    hurt = (6*min(2, quest.danger) if won else 10 + 8*min(2, quest.danger)) + 2*max(0, quest.danger-2)
    damage = wounds(db, state, members, hurt, choices)
    graph = world.load(db)
    for name in members:
        node, others = graph.nodes[name], [n for n in members if n != name]
        world.apply(graph, dict(actor=name, target=others[0], kind=kind))
        for other in others[1:]:
            graph[name][other]["trust"] = min(100, graph[name][other]["trust"] + 5*won)
        wound = damage[name]
        before = node["health"]
        node["health"], node["pain"] = max(5, node["health"]-wound), min(100, node["pain"]+wound)
        node["coins"] += share(group, name, members) * won
        db.execute("UPDATE characters SET profile=? WHERE name=?", (json.dumps(node), name))
        fear.frighten(db, name, before, minute, quest.place, f"on a quest to {quest.aim}")
        for other in others:
            db.execute("UPDATE relations SET bond=? WHERE source=? AND target=?", (json.dumps(graph[name][other]), name, other))
            save(db, name, Observation(f"{key_of(state)}:{other}", minute, "self", kind, name, other, quest.place,
                                       f"{name} and {other} {'managed' if won else 'failed'} to {quest.aim}"))
    chapters.ended(db, minute, state, members, won)
    paid = ", ".join(f"{n} {share(group, n, members)}" for n in members)
    note(db, minute, f"{names(members)} {'managed' if won else 'failed'} to {quest.aim}" + (f" · coins: {paid}" if won else " · no pay"))
    for name in members:
        _, _, target = choices.get(name, "").partition("@")
        if target in members:
            for observer in (target, name):
                save(db, observer, Observation(f"guard:{minute}:{name}", minute, "self", "protected", target, name, quest.place,
                                               f"{name} protected {target} on the quest"))
            attack.closer(db, target, name, 15)
            attack.change(db, target, gratitude=25)
            note(db, minute, f"{name} protected {target} on the quest.", name, target)


def expire(db, minute):
    """The notice comes down, unless a party is out on that quest or a newer one hangs there."""
    quest = get(db)
    if quest.get("phase") != "open" or quest["id"] + OPEN > minute:
        return
    put(db, None)
    put(db, None, "party")
    note(db, minute, "The quest notice at the inn was taken down.")


# --- In words ---

def names(people, avoid=()):
    people = [n + (", whom you are keeping away from" if n in avoid else "") for n in people]
    return ", ".join(people[:-1]) + " and " + people[-1] if len(people) > 1 else "".join(people)


def facts(quest, bonus=0):
    return (f"It pays {money.count(quest.pay + bonus)} in all, takes {MINUTES//60} hours and at least {LEAST} people. Danger: {DANGER[quest.danger]}. "
            "The more people come and the fitter they are, the better it goes. If it fails, there is no pay and people get hurt.")


def condition(db, actor):
    """What setting out in their present state means, as far as it matters."""
    from .helping import profile
    a, text = profile(db, actor), ""
    if a.get("illness", 0) >= 20:
        text += " You are sick. That makes you weaker and success less likely, and illness only passes while you sleep or rest, not on the way."
    if a["hunger"] >= food.VISIBLE:
        text += f" You are hungry, and nobody eats on the way. It would be {MINUTES//60} hours until you can."
    if worn := strain.fact(a, KIND):
        text += worn.removeprefix(".") + "."
    return text


def leaving(group, minute):
    return ("today" if group["leaves"]//DAY == minute//DAY else "tomorrow") + f" at {LEAVES//60:02d}:00"


def described(db, actor, minute):
    from .invites import memories
    return plans(db, actor, minute) + memories(db, actor)


def plans(db, actor, minute):
    """What they know of an open quest, and of the party they belong to."""
    key, group = offer(db, actor, minute), party(db)
    if group and actor in group["members"]:
        quest = CHAPTERS[group["kind"]]
        if get(db).get("phase") == "out":
            text = f"You are out with {names(n for n in group['members'] if n != actor)} to {quest.aim}."
            if "moment" in group:
                text += f" {group['moment']} You {action(group['choices'][actor])}."
                if returning(group, actor):
                    text += " You are on your way home."
            return [text]
        if group["leader"] is None:
            others = names(n for n in group["members"] if n != actor)
            return [f"You agreed with the innkeeper to {quest.aim} with {others}, {leaving(group, minute)}. Your share is {money.count(share(group, actor))}. {facts(quest, group['bonus'])} Anyone asleep or too weak for the way cannot come then." + before(db, group["kind"], actor)]
        with_whom = names(n for n in group["members"] if n != actor and (actor == group["leader"] or n == group["leader"]))
        return [f"You agreed to set out {leaving(group, minute)} with {with_whom} to {quest.aim}. {facts(quest)} Anyone asleep or too weak for the way cannot come then." + before(db, group["kind"], actor)]
    if not key:
        return []
    _, posted, kind = key.split(":")
    hours = (int(posted) + OPEN - minute + 59) // 60
    return [f"The inn has a notice for a quest, open for {hours} more hour{'s'*(hours != 1)}: {CHAPTERS[kind].aim}. {facts(CHAPTERS[kind])} Someone has to ask others to come along." + before(db, kind, actor)]


def words(db, speaker, other, choice, minute):
    """One choice in plain words."""
    verb, _, plan = choice.partition(":")
    leader = speaker if choice == MOVE or plan == "terms" else other
    group = group_for(db, leader, minute)
    quest = CHAPTERS[group["kind"]]
    if choice == MOVE:
        others = [n for n in group["members"] if n != speaker]
        coins = share(group | dict(members=group["members"] | {other: 0}), other)
        return f"ask {other} to come with you{' and '+names(others) if others else ''} to {quest.aim}, {leaving(group, minute)}, for {money.count(coins)} each with that many people. Danger: {DANGER[quest.danger]}" + (f".{condition(db, speaker)}".rstrip("."))
    if plan == "terms":
        wish = get(db, "terms")
        if verb == "refuse":
            return f"do not agree, so {other} stays home"
        return (f"agree to {money.count(EXTRA)} more for {other}, which everyone else pays for" if wish["choice"] == "more:quest" else
                f"agree to leave {wish['choice'][8:]} behind, who expects to come, so that {other} comes")
    if verb == "without":
        return f"say you only come if {plan} stays home"
    return dict(accept=f"say you will come along {leaving(group, minute)}", more=f"say you only come for {money.count(EXTRA)} more than an equal share", refuse="say no")[verb]


def asked(db, speaker, other, choices, minute):
    """What the other just asked of them, with everything they were told about it."""
    if "accept:quest" in choices:
        from .distance import active
        group = group_for(db, other, minute)
        quest, members = CHAPTERS[group["kind"]], [*group["members"], speaker]
        also = names((n for n in group["members"] if n != other), active(db, speaker))
        coins = share(group | dict(members=group["members"] | {speaker: 0}), speaker, members)
        return (f"{other} asked you to come along to {quest.aim}, {leaving(group, minute)}." + (f" {also} already agreed to come." if also else "")
                + f" With {len(members)} people your share would be {money.count(coins)}. {facts(quest)}{condition(db, speaker)}" + before(db, group["kind"], speaker))
    if "accept:terms" in choices:
        wish = get(db, "terms")["choice"]
        return f"{other} will only come for {money.count(EXTRA)} more than an equal share." if wish == "more:quest" else f"{other} will only come if {wish[8:]} stays home."
    return None


def going(db, actor, coming, missing):
    """What someone knows when the party is about to leave."""
    from .distance import active
    group = party(db)
    quest = CHAPTERS[group["kind"]]
    return (f"The party is about to leave to {quest.aim}. Coming: you and {names((n for n in coming if n != actor), active(db, actor))}. "
            + "".join(f"{n}{' was' if why != 'changed their mind' else ''} {why} and stays behind. " for n, why in missing.items())
            + f"With {len(coming)} people your share would be {money.count(share(group, actor, coming))}. {facts(quest, group.get('bonus', 0))}{condition(db, actor)}")


def senses(db, actor, minute):
    from . import chapters
    found = chapters.known(db, actor, minute)
    if offer(db, actor, minute):
        found["quest"] = True
    return found


def card(db, actor, minute):
    """For the page: what they agreed to."""
    group = party(db)
    if not group or actor not in group["members"] or get(db).get("phase") == "out":
        return None
    return f"Sets out {leaving(group, minute)} with {names(n for n in group['members'] if n != actor)} to {CHAPTERS[group['kind']].aim}"


def returning(group, actor):
    choices = group["choices"]
    return choices[actor] == "back" or sum(c != "back" for c in choices.values()) < LEAST


def overview(db, minute):
    """For the page: the quest, wherever it stands."""
    state, group = get(db), party(db)
    if not state:
        return None
    quest = CHAPTERS[state["kind"]]
    text = (f"{names(group['members'])} are out to {quest.aim}." if state["phase"] == "out" else
            f"The inn has a quest for {money.count(quest.pay + group.get('bonus', 0))}: {quest.aim}. Danger: {DANGER[quest.danger]}."
            + (f" {names(group['members'])} set out {leaving(group, minute)}." if group else ""))
    if "moment" in group:
        text += " " + group["moment"] + " " + " ".join(f"{n} {action(c)}." for n, c in group["choices"].items())
    from .invites import panel
    text += before(db, state["kind"])
    return dict(kind=state["kind"], phase=state["phase"], place=quest.place, text=text, invite=panel(db, state, group, minute))


# --- Without a model ---

def want(view, group, people):
    """How much this quest appeals to them, with this many people."""
    a, quest = view.attributes, CHAPTERS[group["kind"]]
    coins = (quest.pay + group.get("bonus", 0) - sum(group["members"].values())) // people + group["members"].get(view.actor, 0)
    return dict(cause=.6*a[quest.value], interest=.2*a["adventure"] + .2*a["courage"], pay=min(35, .8*coins), confidence=.3*(a["confidence"]-50),
                danger=-min(2, quest.danger)*(6 + .5*a["caution"]), numbers=6*(people-2), tired=-.4*a["fatigue"] - .4*(100-a["health"]))


def scores(db, view):
    """Reasons to ask each person who is here, as (choice, parts)."""
    from .favors import around
    for other in around(db, view.actor):
        if can_ask(db, view.actor, other, view.minute):
            group = group_for(db, view.actor, view.minute)
            people = len(group["members"]) + 1
            # Two can go. More make it safer, which matters when it is dangerous.
            need = 15 if people == 2 else 12*CHAPTERS[group["kind"]].danger - 20
            yield f"{MOVE}@{other}", dict(want(view, group, people), company=.22*regard(view.relationships[other]), need=need)


def answer(db, view, other, choices, roll):
    bond = regard(view.relationships[other])
    if "accept:terms" in choices:
        group, wish = group_for(db, view.actor, view.minute), get(db, "terms")["choice"]
        if wish == "more:quest":
            yes = sum(want(view, group, len(group["members"])+1).values()) + .2*bond - EXTRA >= 30 + roll%17
            return ("accept:terms", "It is worth it to have them along.") if yes else ("refuse:terms", "Everyone gets the same.")
        yes = bond > regard(view.relationships[wish[8:]]) + 10
        return ("accept:terms", f"I would rather go with {other}.") if yes else ("refuse:terms", f"{wish[8:]} already has my word.")
    group = group_for(db, other, view.minute)
    value = sum(want(view, group, len(group["members"])+1).values()) + .3*bond
    if other in view.attributes.get("distance", ()) or bond <= -40:
        return "refuse:quest", "Not with them."
    bar = 30 + roll%17
    if value >= bar:
        if unwelcome := next((c for c in choices if c.startswith("without:")), None):
            return unwelcome, f"I do not want {unwelcome[8:]} near me."
        return "accept:quest", "It is worth doing."
    if value + 8 >= bar:
        return "more:quest", "For that pay it is hardly worth it."
    return "refuse:quest", "That is not for me."


def decide(db, view, coming, roll):
    """Whether they still go, now that everyone is there."""
    group = party(db)
    value = sum(want(view, group, len(coming)).values()) + .3*view.attributes["duty"]
    if apart := next((n for n in coming if n in view.attributes.get("distance", ())), None):
        return dict(choice=STAY, thought=f"I am not going anywhere with {apart}.")
    return dict(choice=GO, thought="I said I would come.") if value >= 15 + roll%11 else dict(choice=STAY, thought="This is not the day for it.")


VOICE = {
    "Wizard": {"with": "I would come in the company of {}.", "rest": "I would come if {} could stay home to recover.", "party": "There is a quest at the inn. I would value your company on it.", "accept:quest": "Very well. I shall come.", "more:quest": "For somewhat more pay, I would come.",
               "without": "I shall come, provided {} does not.", "refuse:quest": "I must decline.", "accept:terms": "Agreed.", "refuse:terms": "That I cannot promise."},
    "Knight": {"with": "I'm in if {} comes too!", "rest": "I'm in if {} gets some rest at home!", "party": "There's a quest at the inn! Come with me!", "accept:quest": "Count me in!", "more:quest": "Pay me a bit more and I'm in!",
               "without": "I'm in, but not with {}!", "refuse:quest": "No. Not that one.", "accept:terms": "Done!", "refuse:terms": "No deal!"},
    "Cleric": {"with": "I'd come with {}, dear.", "rest": "I'd come if {} stays home to rest, dear.", "party": "There's a quest at the inn, dear. Would you come with me?", "accept:quest": "Of course I'll come, dear.", "more:quest": "Could I have a little more for it, dear?",
               "without": "I'd come, dear, but not with {}.", "refuse:quest": "I'm sorry, that's not for me.", "accept:terms": "Of course, dear.", "refuse:terms": "I'm sorry, I can't do that."},
    "Ranger": {"with": "With {} along? I'm in!", "rest": "Sure, if {} sits this one out to rest!", "party": "Hey, there's a quest at the inn! Coming along?", "accept:quest": "I'm in! Let's go!", "more:quest": "Throw in a few more coins and I'm in!",
               "without": "Sure, if {} stays home!", "refuse:quest": "Nope, not for me!", "accept:terms": "Deal!", "refuse:terms": "No way!"},
}


def say(speaker, choice):
    verb, _, plan = choice.partition(":")
    return VOICE[speaker][verb].format(plan) if verb in ("party", "without", "with", "rest") else VOICE[speaker][choice]


def ours(choices):
    return "refuse:quest" in choices or "refuse:terms" in choices
