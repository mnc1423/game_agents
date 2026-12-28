"""Let a local model decide what one NPC does next. Code offers what is possible and nothing more."""
import hashlib
import json
from urllib.request import Request, urlopen

from motivation.utility import regard
from simulation.clock import Clock
from simulation.consequences import ACTIVITIES
from simulation.memory import ago
from simulation.perception import perspective
from speech import DOING, VOICES, at, context, unknown

ABOUT = {"rest": "sleep for 4 hours, the only way to recover from tiredness", "study": "read and learn for 2 hours, slightly tiring",
         "train": "hard physical practice for 2 hours, very tiring and it hurts"}
# Used until the player writes an ambition for the character.
WANTS = {"Wizard": "to understand magic better than anyone, through patient study",
         "Knight": "to be the strongest fighter alive, through hard training",
         "Cleric": "to learn every remedy and keep friends well",
         "Ranger": "to stay quick and sharp, and never sit still for long"}


def company(view, place):
    """Who the NPC sees or last saw at a place, and how they feel about them."""
    notes = []
    for m in view.memories:
        if m.place == place:
            value = regard(view.relationships[m.subject])
            feeling = ", whom you resent" if value <= -60 else ", a close friend" if value >= 50 else ""
            when = "is there now" if place == view.location else f"was there {ago(view.minute-m.minute)}"
            notes.append(f"{m.subject}{feeling}, {when}")
    return " (" + "; ".join(notes) + ")" if notes else " (nobody there that you know of)"


def options(db, actor):
    """Every feasible action by ID. Being busy adds the choice to carry on."""
    view = perspective(db, actor)
    busy = db.execute("SELECT kind FROM events WHERE actor=? AND done=0 AND kind IN ('rest','study','train')",
                      (actor,)).fetchone()
    found = {}
    if busy:
        found["stay"] = (f"stay {at(view.location)} and keep {DOING[busy[0]]}{company(view, view.location)}", busy[0], view.location)
    for kind, module in ACTIVITIES.items():
        for action in module.propose(view):
            if busy and action.place == view.location:
                continue
            found[f"{kind}@{action.place}"] = (f"{kind} {at(action.place)}, {ABOUT[kind]}{company(view, action.place)}", kind, action.place)
    if not busy:
        found["wait"] = (f"stand around {at(view.location)} for half an hour, which gains and recovers nothing{company(view, view.location)}", None, view.location)
    return found


def decide(model, db, actor, *, base, token=None, seed=7):
    """One model call. The reply can only name an offered action."""
    layers = context(db, actor)
    layers.pop("Decision")
    ambition = perspective(db, actor).attributes["ambitions"]
    layers = {"You want": [ambition or WANTS[actor]], **layers}
    offered = options(db, actor)
    # A fixed shuffle, so the first option listed is not favored.
    order = sorted(offered, key=lambda k: hashlib.sha256(f"{seed}:{actor}:{k}".encode()).digest())
    facts = "\n".join(f"{name}: {' '.join(items) if items[0].endswith('.') else ', '.join(items)}"
                      for name, items in layers.items() if items)
    system = (f"You are {actor}, {VOICES[actor]}.\n"
              f"Your own notes, the only things you know:\n{facts}\n\n"
              "Decide for yourself what to do next, as this person would. Weigh what you want against your body, feelings, "
              "memories, and who is or may be at each place. Going somewhere means being around whoever is there.\n"
              "thought: your honest private reason in one short sentence, using only your notes.\n"
              "choice: the ID of the action that follows from your thought.\n"
              "say: what you say aloud about it, in your own voice, under 20 words.")
    user = "What you can do now:\n" + "\n".join(f"- {k}: {offered[k][0]}" for k in order)
    schema = dict(type="object", additionalProperties=False, required=["thought", "choice", "say"], properties=dict(
        thought=dict(type="string", maxLength=220), choice=dict(type="string", enum=order),
        say=dict(type="string", maxLength=160)))
    body = dict(model=model, temperature=.6, top_p=.9, seed=seed, max_tokens=160,
                messages=[dict(role="system", content=system), dict(role="user", content=user)],
                response_format=dict(type="json_schema", json_schema=dict(name="decision", strict=True, schema=schema)))
    headers = {"Content-Type": "application/json"} | ({"Authorization": "Bearer "+token} if token else {})
    with urlopen(Request(base+"/chat/completions", json.dumps(body).encode(), headers), timeout=60) as response:
        reply = json.loads(json.load(response)["choices"][0]["message"]["content"] or "")
    _, kind, place = offered[reply["choice"]]
    said = f"{reply['thought']} {reply['say']}"
    return dict(choice=reply["choice"], kind=kind, place=place, thought=reply["thought"].strip(),
                say=reply["say"].strip(), layers=layers, unknown=[n for n in unknown(layers, said) if n != actor])


class Mind:
    """Decides for every NPC with one model. After a failure the scores take over for the rest of the run."""

    def __init__(self, model, base, token=None):
        self.model, self.base, self.token = model, base, token
        self.calls = 0
        self.failed = False

    def __call__(self, db, actor):
        if self.failed:
            return None
        save, = db.execute("SELECT value FROM meta WHERE key='seed'").fetchone()
        key = f"{save}:{actor}:{Clock(db).minute}"
        seed = int(hashlib.sha256(key.encode()).hexdigest()[:7], 16)
        for attempt in range(2):
            self.calls += 1
            try:
                return decide(self.model, db, actor, base=self.base, token=self.token, seed=seed+attempt)
            except (ValueError, KeyError, IndexError, TypeError):
                continue
            except OSError:
                break
        self.failed = True
        return None
