"""The innkeeper asks everyone separately about the same party."""
from actions import lost, money
from actions.questing import EXTRA, KIND, LEAST, MOST, CHAPTERS
from motivation.utility import regard
from . import distance, helping, quests
from .happenings import people, queue, roll
from .perception import asleep, nearby, perspective

LIMIT = 6
YES, MORE, NO = quests.REPLIES


def candidates(db):
    away = {n for n, in db.execute("SELECT actor FROM events WHERE done=0 AND kind=?", (KIND,))}
    found = {}
    for name in people(db):
        a = helping.profile(db, name)
        place = a["location"]
        why = "lost" if place == lost.PLACE else "asleep" if asleep(db, name) else None
        if name in away:
            why = "out on a quest"
        found[name] = dict(place=place, why=why, signs=list(helping.signs(a).values()))
    return found


def close(state):
    """Keep the count if the party falls apart before leaving."""
    if offers := state.pop("offers", None):
        state["used"] = state.get("used", 0) + len(offers)


def panel(db, state, group, minute):
    if group:
        return dict(message="A party has formed." if group["leader"] else "The party agreed with the innkeeper.")
    if not (leaves := quests.departure(state, minute)):
        return dict(message="There is no time left to form a party.")
    offers = state.get("offers", [])
    revision = state.get("used", 0) + len(offers)
    current = offers[-1] if offers else None
    if current and current["group"]["leaves"] != leaves:
        current = None
    return dict(quest=state["id"], revision=revision, left=LIMIT-revision, people=candidates(db),
                departure=quests.leaving(dict(leaves=leaves), minute), current=current)


def trusted(view, name):
    bond = view.relationships[name]
    return regard(bond) >= 50 or bond["trust"] >= 70


def options(db, view, group, available):
    actor, members = view.actor, group["members"]
    seen = helping.remembered(db, view)
    here = nearby(db, view.location)
    for name in here:
        seen[name] = helping.signs(helping.profile(db, name))
    avoid = quests.objections(db, actor, group)
    choices = {YES: "come along"}
    if not members[actor]:
        choices[MORE] = f"come only for {money.count(EXTRA)} more than an equal share"
    for name in members:
        if name == actor or len(members) <= LEAST:
            continue
        if name in avoid or regard(view.relationships[name]) <= -60:
            choices["without:"+name] = "come only without "+name
        signs = seen.get(name, {})
        if "tend" in signs or "nurse" in signs or signs.get("feed", "").startswith("exhausted"):
            looks = " and ".join(signs.values())
            fact = f"{name} looks {looks}" if name in here else f"{name} looked {looks} when you last met"
            choices["rest:"+name] = f"come only if {name} stays home to rest. {fact}"
    apart = distance.active(db, actor)
    for name in available:
        if name not in members and name not in apart and trusted(view, name):
            choices["with:"+name] = f"come only if {name} comes too"
    choices[NO] = "say no"
    return choices


def score(db, view, group, choices):
    members = group["members"]
    bonds = [regard(view.relationships[n]) for n in members if n != view.actor]
    value = sum(quests.want(view, group, len(members)).values()) + .3*sum(bonds)/len(bonds)
    bar = 30 + roll(db, "invite", group["quest"], view.actor)%17
    if value >= bar-8:
        for verb in ("without", "rest", "with"):
            for key in choices:
                if key.startswith(verb+":"):
                    other = key.split(":")[1]
                    if verb == "without" or trusted(view, other):
                        return key
    if value >= bar:
        return YES
    return MORE if MORE in choices and value >= bar-8 else NO


def answer(db, actor, group, available, mind):
    view = perspective(db, actor)
    choices = options(db, view, group, available)
    quest = CHAPTERS[group["kind"]]
    shares = ", ".join(f"{n} {money.count(quests.share(group, n))}" for n in group["members"])
    offer = (f"The innkeeper asked you to {quest.aim}, leaving {quests.leaving(group, view.minute)}. "
             f"The innkeeper stays home and asks everyone separately. You do not know what the others answer. Invited: {quests.names(group['members'])}. Shares: {shares}. "
             + quests.facts(quest, group["bonus"]) + quests.condition(db, actor) + quests.before(db, group["kind"], actor))
    ask = getattr(mind, "invite", None)
    pick = ask(db, actor, offer, choices) if ask else None
    if pick and pick.get("choice") in choices and pick.get("say") and pick.get("thought"):
        choice, line = pick["choice"], pick["say"]
    else:
        choice = score(db, view, group, choices)
        line = quests.say(actor, choice)
    verb, _, other = choice.partition(":")
    grant = {"more": f"Give {actor} {EXTRA} more", "without": f"Leave {other} out",
             "rest": f"Leave {other} out so that {other} can rest", "with": f"Invite {other} too"}
    words = {NO: "no", YES: "yes"}.get(choice, choices[choice].partition(". ")[0].replace("come only", "only"))
    return dict(choice=choice, words=words, say=line, grant=grant.get(verb))


def met(choice, actor, members):
    verb, _, other = choice.partition(":")
    if verb == "more":
        return bool(members.get(actor))
    if verb == "with":
        return other in members
    return other not in members


def memories(db, actor):
    """What was said about the quest that is still going on."""
    return quests.get(db, "innkeeper").get(actor, []) if quests.get(db) else []


def remember(db, group, answers, previous):
    notes = quests.get(db, "innkeeper")
    for actor, reply in previous.items():
        lines = notes[actor]
        if actor not in answers:
            lines[-1] += " The innkeeper left you out."
        if reply["grant"] and actor in answers:
            kept = met(reply["choice"], actor, group["members"])
            lines[-1] += " The next offer met your condition." if kept else " The next offer did not meet your condition."
    for actor, reply in answers.items():
        coins = money.count(quests.share(group, actor))
        words = reply["words"]
        others = quests.names(n for n in group["members"] if n != actor)
        notes.setdefault(actor, []).append(f"The innkeeper asked you to {CHAPTERS[group['kind']].aim} with {others} for {coins}.{quests.before(db, group['kind'], actor)} You answered {words}. You said, “{reply['say']}”")
    quests.put(db, notes, "innkeeper")


def apply(db, minute, data, agree=False, mind=None):
    state = quests.get(db)
    if state.get("phase") != "open" or quests.party(db) or not (leaves := quests.departure(state, minute)):
        raise ValueError("No quest is available.")
    offers = state.setdefault("offers", [])
    revision = state.get("used", 0) + len(offers)
    if any(type(data.get(k)) is not int for k in ("quest", "revision")) or data["quest"] != state["id"] or data["revision"] != revision:
        raise ValueError("The offer has changed.")
    current = offers[-1] if offers else {}
    available = [n for n, person in candidates(db).items() if not person["why"]]
    if agree:
        if set(data) != {"quest", "revision"} or not current or not current["ready"]:
            raise ValueError("The party has not agreed.")
        group = current["group"]
        if group["leaves"] != leaves or not all(n in available for n in group["members"]):
            raise ValueError("The party is no longer available.")
        close(state)
        quests.put(db, state)
        quests.put(db, group, "party")
        queue(db, "muster", group["leaves"])
        quests.note(db, minute, f"{quests.names(group['members'])} agreed with the innkeeper to {CHAPTERS[group['kind']].aim}.")
        return
    if revision >= LIMIT or set(data) - {"quest", "revision", "members", "bonus", "grant"}:
        raise ValueError("Invalid offer.")
    roster, bonus = data.get("members"), data.get("bonus")
    if (not isinstance(roster, list) or not LEAST <= len(roster) <= MOST or not all(n in available for n in roster)
            or len(set(roster)) != len(roster) or type(bonus) is not int or bonus not in (0, 10, 20)):
        raise ValueError("Expected two to four available people and 0, 10 or 20 extra coins.")
    old = current.get("group", {}).get("members", {})
    members = {n: old.get(n, 0) for n in available if n in roster}
    if "grant" in data:
        actor = data["grant"]
        if not isinstance(actor, str) or actor not in members or actor not in current.get("answers", {}):
            raise ValueError("Unknown request.")
        reply = current["answers"][actor]
        if not reply["grant"] or (reply["choice"] == MORE and members[actor]):
            raise ValueError("No such request.")
        if reply["choice"] == MORE:
            members[actor] = EXTRA
        elif not met(reply["choice"], actor, members):
            raise ValueError("The party does not match the request.")
    group = dict(quest=state["id"], kind=state["kind"], leaves=leaves, leader=None, members=members, dropped=[], bonus=bonus)
    answers = next((o["answers"] for o in offers if o["group"] == group), None)
    if answers is None:
        answers = {n: answer(db, n, group, available, mind) for n in members}
    remember(db, group, answers, current.get("answers", {}))
    shares = {n: quests.share(group, n) for n in members}
    offers.append(dict(group=group, answers=answers, shares=shares, ready=all(a["choice"] == YES for a in answers.values())))
    quests.put(db, state)
