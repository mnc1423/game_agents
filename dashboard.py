"""Local web server for the simulation and the pages that explain it."""
from contextlib import closing
import sqlite3
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from time import monotonic
import signal
from collections import deque
from models.model_catalog import ModelError, discover, runner, server_binary

import mindmap
import world
from simulation import activities, apologies, compare, happenings, invites
from models import why
from models.agent import Mind, decide as decide_action
from simulation.helping import helpable
from simulation.perception import asleep
from simulation.talking import chat, partners
from lab import cases, saving
from lab.scenarios import SAVES, arguments, suite, evaluate, hear, choose
from characters.speech import context, speak

PAGE = Path(__file__).with_name("pages") / "simulation.html"
lock = Lock()
advance_lock = Lock()
compare_lock = Lock()


class Live:
    """What the model is asked and answers, as it happens. A step is only saved when it is over, so the save is too late for this."""

    def __init__(self):
        self.lock, self.number, self.last = Lock(), 0, deque(maxlen=20)

    def __call__(self, minute, actor, kind, asked, result):
        shown = why.described(None, minute, actor, kind, asked, result) | {"thinking": result is None}
        with self.lock:
            self.number += 1
            # An answer takes the place of its question, and so does a second try after a bad answer.
            old = self.last.pop() if self.last and self.last[-1]["thinking"] else None
            self.last.append(shown | {"number": self.number, "first": old["first"] if old and old["actor"] == actor else self.number})

    def since(self, number):
        with self.lock:
            return dict(number=self.number, thinking=bool(self.last) and self.last[-1]["thinking"], decisions=[d for d in self.last if d["number"] > number])

    def rest(self):
        """The run is over, so nobody is thinking any more."""
        with self.lock:
            if self.last and self.last[-1]["thinking"]:
                self.last.pop()


live = Live()


def overview(db):
    """The game now, and for everyone what a model would be told, sorted into state, situation and memory."""
    if not db.in_transaction:
        with db:
            db.execute("BEGIN")
            return overview(db)
    state = activities.overview(db)
    # A missing purse may be noticed long after the theft.
    found = db.execute("""SELECT event_id,MIN(minute),fact FROM observations WHERE kind='stolen' AND source='seen'
                          GROUP BY event_id ORDER BY MIN(minute) DESC LIMIT 1""").fetchone()
    state["noticed_theft"] = dict(id=found[0], minute=found[1], fact=found[2]) if found else None
    # The recap needs all of today and yesterday, the journal on the page only shows the latest entries.
    first = db.execute("SELECT MIN(rowid) FROM journal WHERE note LIKE ? OR note LIKE ?", [f"Day {state['minute']//1440+n} %" for n in (0, 1)]).fetchone()[0]
    state["recent"] = [note for note, in db.execute("SELECT note FROM journal WHERE rowid>=? ORDER BY rowid DESC", (first or 0,))]
    for person in state["characters"]:
        person["notes"] = why.now(db, person["name"], person["reason"] or "")
    return state


def simulate(path, data):
    """Run one request. A "mind" is the model that decides for the NPCs."""
    if path in ("/sim/invite", "/sim/event") and "mind" in data and not isinstance(data["mind"], str):
        raise ValueError("Expected a model name.")
    key = data.pop("mind", None) if path in ("/sim/auto", "/sim/advance", "/sim/invite", "/sim/event") else None
    if key is None:
        return run(path, data)
    model = discover().get(key) if isinstance(key, str) else None
    if not model:
        raise ValueError("Model unavailable. Reload the page and select a model.")
    if not lock.acquire(False):
        raise ValueError("The model is busy. Try again shortly.")
    try:
        mind = Mind(model.name, runner.endpoint(model), runner.token, model.key, model.label, live)
        result = run(path, data, mind)
        return result | {"mind": model.label, "decisions": mind.calls, "mind_failed": mind.failed}
    except ModelError as exc:
        raise ValueError(str(exc)) from exc
    finally:
        live.rest()
        lock.release()


def bubbles(db):
    """The last chat of everyone, as kept in the save."""
    return dict(db.execute("SELECT key,value FROM meta WHERE key GLOB 'talk:*'"))


def run(path, data, mind=None):
    if path in ("/sim/invite", "/sim/agree"):
        with advance_lock, closing(sqlite3.connect(world.DB)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                invites.apply(db, activities.Clock(db).minute, data, path == "/sim/agree", mind)
            return overview(db)

    if path == "/sim/compare":
        if set(data) != {"change", "days", "rolls"}:
            raise ValueError("Expected a change, the days and whether to repeat it.")
        if not compare_lock.acquire(False):
            raise ValueError("Another comparison is still running. Try again shortly.")
        try:
            return compare.compare(world.DB, **data)
        finally:
            compare_lock.release()

    if path == "/sim/new":
        if set(data) != {"confirm"} or data["confirm"] is not True:
            raise ValueError("Confirm before starting a new game.")
        with advance_lock:
            try:
                backup = world.new_game(world.DB)
            except (OSError, sqlite3.Error) as exc:
                raise ValueError(f"New game not started. Your save is unchanged. {exc}") from exc
            with closing(sqlite3.connect(world.DB)) as db:
                # Days in which something can happen are the usual ones. The World tab turns it off.
                with db:
                    happenings.set_random(db, True)
                return overview(db) | {"backup": f"backups/{backup.name}"}

    if path == "/sim/auto":
        if set(data) != {"on"} or type(data["on"]) is not bool:
            raise ValueError("Expected a boolean on flag.")
        with advance_lock, closing(sqlite3.connect(world.DB)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                activities.set_auto(db, data["on"], mind)
            return overview(db)

    if path == "/sim/events":
        if set(data) != {"on"} or type(data["on"]) is not bool:
            raise ValueError("Expected a boolean on flag.")
        with advance_lock, closing(sqlite3.connect(world.DB)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                happenings.set_random(db, data["on"])
            return overview(db)

    if path == "/sim/thieves":
        if set(data) != {"on"} or type(data["on"]) is not bool:
            raise ValueError("Expected a boolean on flag.")
        with advance_lock, closing(sqlite3.connect(world.DB)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                happenings.set_thieves(db, data["on"])
            return overview(db)

    if path == "/sim/event":
        if set(data) != {"kind"}:
            raise ValueError("Expected the kind of event.")
        with advance_lock, closing(sqlite3.connect(world.DB)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                happenings.trigger(db, data["kind"], mind)
            return overview(db)

    if path == "/sim/start":
        if set(data) != {"actor", "kind"} or not all(isinstance(v, str) for v in data.values()):
            raise ValueError("Expected an actor and activity kind.")
        with closing(sqlite3.connect(world.DB)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                activities.start(db, data["kind"], data["actor"])
            return overview(db)

    minutes = data.get("minutes")
    if data != {"to": "next"} and (
        set(data) != {"minutes"} or type(minutes) is not int or not 1 <= minutes <= 1440
    ):
        raise ValueError("Expected integer minutes from 1 to 1440 or a request for the next finish.")
    with advance_lock, closing(sqlite3.connect(world.DB)) as db:
        clock = activities.Clock(db)
        if minutes is None:
            target = db.execute("SELECT min(minute) FROM events WHERE done=0 AND kind != 'idle' AND actor != 'world'").fetchone()[0]
            if target is None:
                raise ValueError("No pending event.")
        else:
            target = clock.minute + minutes
        before = bubbles(db)
        if minutes is None and activities.autonomous(db):
            finished = ()
            while not finished:
                stop = db.execute("SELECT min(minute) FROM events WHERE done=0").fetchone()[0]
                finished = activities.advance(db, max(clock.minute, stop), mind)
        else:
            finished = activities.advance(db, target, mind)
        result = overview(db)
        result["finished"] = [dict(actor=e.actor, kind=e.kind, minute=e.minute, place=e.location) for e in finished]
        # Chats are over at once, so the page also learns of those that a long step passed by.
        result["talked"] = {key[5:]: json.loads(value).get("other") for key, value in bubbles(db).items() if before.get(key) != value}
        return result


SIM = ("/sim/invite", "/sim/agree", "/sim/start", "/sim/advance", "/sim/auto", "/sim/new", "/sim/event", "/sim/events", "/sim/thieves", "/sim/compare")
PAGES = ("/simulation", "/live", "/compare", "/knowledge", "/why", "/scenarios", "/cases", "/decisions")


class Handler(BaseHTTPRequestHandler):
    def reply(self, data, status=200, mime=None):
        page = isinstance(data, bytes)
        body = data if page else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime if mime == "image/png" else (mime or ("text/html" if page else "application/json")) + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def body(self, limit):
        """The JSON that came with the request."""
        size = int(self.headers.get("Content-Length", 0))
        if not 0 < size <= limit:
            raise ValueError
        return json.loads(self.rfile.read(size))

    def do_GET(self):
        if art := re.fullmatch(r"/art/([a-z0-9-]+)\.png", self.path):
            folder = PAGE.parent.with_name("art")
            image = next((file for kind in ("characters", "places") if (file := folder / kind / f"{art[1]}.png").is_file()), None)
            if not image:
                return self.send_error(404)
            return self.reply(image.read_bytes(), mime="image/png")
        if self.path in ("/scene.js", "/effects.js", "/spells.js", "/places.js", "/stage.js", "/moments.js", "/sound.js", "/words.js", "/nav.js", "/tree.js", "/models.js"):
            return self.reply(PAGE.with_name(self.path[1:]).read_bytes(), mime="text/javascript")
        if re.fullmatch(r"/pixelfx/[a-z]+(/[a-z]+)?/[a-z_][a-z0-9-]*\.js", self.path) and (file := PAGE.with_name("pixelfx") / self.path[9:]).is_file():
            return self.reply(file.read_bytes(), mime="text/javascript")
        if self.path == "/style.css":
            return self.reply(PAGE.with_name("style.css").read_bytes(), mime="text/css")
        if (page := self.path.partition("?")[0]) in PAGES:
            return self.reply(PAGE.with_name(page[1:]+".html").read_bytes())
        if self.path == "/sim":
            with closing(sqlite3.connect(world.DB)) as db:
                return self.reply(overview(db))
        if self.path.startswith("/why/") and self.path[5:] in world.PROFILES:
            with closing(sqlite3.connect(world.DB)) as db:
                return self.reply(why.recent(db, self.path[5:]))
        if re.fullmatch(r"/live/\d{1,9}", self.path):
            return self.reply(live.since(int(self.path[6:])))
        if self.path == "/live/start":
            # What was decided before the server started is in the save. It comes before everything that is counted.
            found = live.since(0)
            if not found["decisions"]:
                with closing(sqlite3.connect(world.DB)) as db:
                    found["decisions"] = [d | {"thinking": False, "first": d["id"]-10**9} for d in why.recent(db, None, 12)[::-1]]
            return self.reply(found)
        if self.path == "/cases/results":
            return self.reply({"models": saving.everything(cases.RESULTS)})
        if self.path == "/minds":
            with closing(sqlite3.connect(world.DB)) as db:
                db.execute("BEGIN")
                return self.reply(mindmap.everything(db))
        if self.path == "/world":
            return self.reply(world.snapshot())
        if self.path == "/suite":
            return self.reply(suite())
        if self.path == "/":
            return self.reply(PAGE.read_bytes())
        if self.path == "/state":
            items = discover()
            binary = server_binary()
            available = bool(binary and binary.is_file() and os.access(binary, os.X_OK))
            choices = [{"id": m.key, "label": m.label, "ready": runner.ready(m),
                        "available": available} for m in items.values()]
            loaded = next((item["id"] for item in choices if item["ready"]), None)
            return self.reply({"online": loaded is not None, "model": loaded, "models": choices})
        self.send_error(404)

    def speak(self):
        db = None
        try:
            data = self.body(2048)
            group, values = data["group"], data["values"]
            chatting = data.get("talk") is True
            if chatting:
                if group not in ("Talking", "Helping", "Apologies"):
                    return self.reply({"error": "Select a Talking, Helping or Apologies case."}, 400)
                other_side, db = SAVES[group][0](**arguments(group, values), decided=False)
                other_side.close()
                aid = None
                if group == "Helping":
                    aid = next(iter(helpable(db, values[0]).get(values[1], [])), None)
                if group == "Apologies" and not apologies.available(db, *values[:2], activities.Clock(db).minute):
                    db.close()
                    return self.reply({"error": "They asked for time. A day has not passed yet."}, 400)
                if not aid and (group == "Helping" or values[1] not in partners(db, values[0])):
                    db.close()
                    return self.reply({"error": "There is no help to offer them now." if group == "Helping" else
                                       "They are asleep or the waiting period has not ended."}, 400)
            else:
                question = data["question"]
                if not isinstance(question, str) or not 1 <= len(question.strip()) <= 200:
                    raise ValueError
                hear(group, values, lambda *_: {})
            deciding = data.get("decide", False) is True
            model = discover().get(data["model"])
        except (ValueError, KeyError, TypeError):
            if db is not None:
                db.close()
            return self.reply({"error": "Check the inputs. The question can be up to 200 characters."}, 400)
        if not model:
            if db is not None:
                db.close()
            return self.reply({"error": "Model unavailable. Reload the page and select a model."}, 400)
        if not lock.acquire(False):
            if db is not None:
                db.close()
            return self.reply({"error": "The model is busy. Try again shortly."}, 409)
        try:
            start = monotonic()
            base = runner.endpoint(model)
            if chatting:
                with db:
                    opening = dict(apologize=True) if group == "Apologies" else dict(aid=aid)
                    result = chat(db, *values[:2], Mind(model.name, base, runner.token), **opening)
                    if result is None:
                        raise ValueError
            elif deciding:
                sides = choose(group, values, lambda db, actor: decide_action(
                    model.name, db, actor, base=base, token=runner.token))
            else:
                sides = hear(group, values, lambda actor, layers: speak(
                    model.name, actor, layers, question.strip(), base=base, token=runner.token))
            if not chatting:
                result = dict(sides=sides)
            result.update(model=model.label, seconds=round(monotonic()-start, 1))
        except ModelError as exc:
            return self.reply({"error": str(exc)}, 502)
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            return self.reply({"error": "No valid reply from the selected model. Try another one."}, 502)
        finally:
            if db is not None:
                db.close()
            lock.release()
        self.reply(result)

    def ask(self):
        """One character of the saved game answers a question from their own notes. Nothing is saved."""
        try:
            data = self.body(2048)
            actor, question = data["actor"], data["question"]
            if actor not in world.PROFILES or not isinstance(question, str) or not 1 <= len(question.strip()) <= 200:
                raise ValueError
            model = discover().get(data["model"])
        except (ValueError, KeyError, TypeError):
            return self.reply({"error": "Pick a character and ask a question of up to 200 characters."}, 400)
        if not model:
            return self.reply({"error": "Pick a dialogue model first."}, 400)
        with closing(sqlite3.connect(world.DB)) as db:
            db.execute("BEGIN")
            if asleep(db, actor):
                return self.reply({"error": f"{actor} is asleep. Advance the simulation until they wake up."}, 400)
            layers = context(db, actor)
        if not lock.acquire(False):
            return self.reply({"error": "The model is busy. Try again shortly."}, 409)
        try:
            start = monotonic()
            result = speak(model.name, actor, layers, question.strip(), base=runner.endpoint(model), token=runner.token)
            result.update(actor=actor, layers=layers, model=model.label, seconds=round(monotonic()-start, 1))
        except ModelError as exc:
            return self.reply({"error": str(exc)}, 502)
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            return self.reply({"error": "No valid reply from the selected model. Try another one."}, 502)
        finally:
            lock.release()
        self.reply(result)

    def why(self):
        """Ask the model a saved question again, with or without one fact. Nothing is saved."""
        try:
            data = self.body(4096)
            number, part, before = data["id"], data.get("part"), data.get("before")
            if type(number) is not int or not isinstance(part, str | None):
                raise ValueError
            if part is not None and not (isinstance(before, dict) and before and all(type(n) is int for n in before.values())):
                raise ValueError
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.reply({"error": "Pick a decision and one of its facts."}, 400)
        try:
            with closing(sqlite3.connect(world.DB)) as db:
                asked, choice = why.load(db, number)
        except ValueError as exc:
            return self.reply({"error": str(exc)}, 404)
        model = discover().get(asked["key"])
        if not model:
            return self.reply({"error": f"{asked['label']} made this decision and is not available now."}, 400)
        if not lock.acquire(False):
            return self.reply({"error": "The model is busy. Try again shortly."}, 409)
        try:
            picks = why.again(asked, part, runner.endpoint(model), runner.token)
        except ModelError as exc:
            return self.reply({"error": str(exc)}, 502)
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            return self.reply({"error": "No valid reply from the model. Try again."}, 502)
        finally:
            lock.release()
        self.reply(dict(picks=picks) | (why.verdict(choice, before, picks) if part is not None else {}))

    def sim(self):
        try:
            if self.headers.get("Content-Type") != "application/json" or not isinstance(data := self.body(4096), dict):
                raise ValueError
        except ValueError:
            return self.reply({"error": "Expected a JSON object up to 4096 bytes."}, 400)
        try:
            self.reply(simulate(self.path, data))
        except ValueError as exc:
            self.reply({"error": str(exc)}, 400)

    def unload(self):
        if not lock.acquire(False):
            return self.reply({"error": "Wait for the current reply before unloading."}, 409)
        try:
            runner.stop()
            self.reply({"unloaded": True})
        finally:
            lock.release()

    def preview(self):
        try:
            data = self.body(512)
            self.reply(evaluate(data["group"], data["values"]))
        except (ValueError, KeyError, TypeError):
            self.reply({"error": "Invalid preview inputs"}, 400)

    POSTS = {"/why/test": why, "/unload": unload, "/preview": preview, "/speak": speak, "/ask": ask}

    def do_POST(self):
        if self.path in SIM:
            return self.sim()
        if self.path not in self.POSTS or self.headers.get("Content-Type") != "application/json":
            return self.send_error(400)
        self.POSTS[self.path](self)


if __name__ == "__main__":
    def shutdown(*_):
        raise SystemExit

    signal.signal(signal.SIGTERM, shutdown)
    world.init(minute=world.START)
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    print("Campfire is ready: http://127.0.0.1:8765/ (Ctrl+C to stop)", flush=True)
    server.serve_forever()
