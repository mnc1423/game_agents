"""Local-only party invitation test bench."""
from contextlib import closing
import sqlite3
import json
import os
import re
from collections import OrderedDict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from time import monotonic
import signal
from models.model_catalog import ModelError, discover, runner, server_binary

import mindmap
import world
from simulation import activities, apologies, compare, happenings
from models import why
from models.agent import Mind, decide as decide_action
from simulation.helping import helpable
from simulation.perception import asleep
from simulation.talking import chat, partners
from lab.scenarios import SAVES, arguments, suite, evaluate, hear, choose
from characters.speech import context, speak
from characters.personalities import MISSIONS
from models.check_model import decide

PAGE = Path(__file__).with_name("pages") / "dashboard.html"
lock = Lock()
advance_lock = Lock()
compare_lock = Lock()
sessions = OrderedDict()


def simulate(path, data):
    """Run one request. A "mind" is the model that decides for the NPCs."""
    key = data.pop("mind", None) if path in ("/sim/auto", "/sim/advance") else None
    if key is None:
        return run(path, data)
    model = discover().get(key) if isinstance(key, str) else None
    if not model:
        raise ValueError("Model unavailable. Reload the page and select a model.")
    if not lock.acquire(False):
        raise ValueError("The model is busy. Try again shortly.")
    try:
        mind = Mind(model.name, runner.endpoint(model), runner.token, model.key, model.label)
        result = run(path, data, mind)
        return result | {"mind": model.label, "decisions": mind.calls, "mind_failed": mind.failed}
    except ModelError as exc:
        raise ValueError(str(exc)) from exc
    finally:
        lock.release()


def bubbles(db):
    """The last chat of everyone, as kept in the save."""
    return dict(db.execute("SELECT key,value FROM meta WHERE key GLOB 'talk:*'"))


def run(path, data, mind=None):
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
            sessions.clear()
            with closing(sqlite3.connect(world.DB)) as db:
                return activities.overview(db) | {"backup": f"backups/{backup.name}"}

    if path == "/sim/auto":
        if set(data) != {"on"} or type(data["on"]) is not bool:
            raise ValueError("Expected a boolean on flag.")
        with advance_lock, closing(sqlite3.connect(world.DB)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                activities.set_auto(db, data["on"], mind)
            return activities.overview(db)

    if path == "/sim/events":
        if set(data) != {"on"} or type(data["on"]) is not bool:
            raise ValueError("Expected a boolean on flag.")
        with advance_lock, closing(sqlite3.connect(world.DB)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                happenings.set_random(db, data["on"])
            return activities.overview(db)

    if path == "/sim/thieves":
        if set(data) != {"on"} or type(data["on"]) is not bool:
            raise ValueError("Expected a boolean on flag.")
        with advance_lock, closing(sqlite3.connect(world.DB)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                happenings.set_thieves(db, data["on"])
            return activities.overview(db)

    if path == "/sim/event":
        if set(data) != {"kind"}:
            raise ValueError("Expected the kind of event.")
        with advance_lock, closing(sqlite3.connect(world.DB)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                happenings.trigger(db, data["kind"])
            return activities.overview(db)

    if path == "/sim/start":
        if set(data) != {"actor", "kind"} or not all(isinstance(v, str) for v in data.values()):
            raise ValueError("Expected an actor and activity kind.")
        with closing(sqlite3.connect(world.DB)) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                activities.start(db, data["kind"], data["actor"])
            return activities.overview(db)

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
        result = activities.overview(db)
        result["finished"] = [dict(actor=e.actor, kind=e.kind, minute=e.minute, place=e.location) for e in finished]
        # Chats are over at once, so the page also learns of those that a long step passed by.
        result["talked"] = {key[5:]: json.loads(value).get("other") for key, value in bubbles(db).items() if before.get(key) != value}
        return result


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

    def do_GET(self):
        if art := re.fullmatch(r"/art/([a-z0-9-]+)\.png", self.path):
            folder = PAGE.parent.with_name("art")
            image = next((file for kind in ("characters", "places") if (file := folder / kind / f"{art[1]}.png").is_file()), None)
            if not image:
                return self.send_error(404)
            return self.reply(image.read_bytes(), mime="image/png")
        if self.path in ("/scene.js", "/backdrop.js", "/effects.js", "/town.js", "/places.js", "/stage.js", "/words.js"):
            return self.reply(PAGE.with_name(self.path[1:]).read_bytes(), mime="text/javascript")
        if self.path == "/simulation":
            return self.reply(PAGE.with_name("simulation.html").read_bytes())
        if self.path == "/sim":
            with closing(sqlite3.connect(world.DB)) as db:
                return self.reply(activities.overview(db))
        if self.path == "/compare":
            return self.reply(PAGE.with_name("compare.html").read_bytes())
        if self.path == "/knowledge":
            return self.reply(PAGE.with_name("knowledge.html").read_bytes())
        if self.path == "/why":
            return self.reply(PAGE.with_name("why.html").read_bytes())
        if self.path.startswith("/why/") and self.path[5:] in world.PROFILES:
            with closing(sqlite3.connect(world.DB)) as db:
                return self.reply(why.recent(db, self.path[5:]))
        if self.path == "/minds":
            with closing(sqlite3.connect(world.DB)) as db:
                db.execute("BEGIN")
                return self.reply(mindmap.everything(db))
        if self.path == "/graph":
            return self.reply(PAGE.with_name("graph.html").read_bytes())
        if self.path == "/world":
            return self.reply(world.snapshot())
        if self.path == "/scenarios":
            return self.reply(PAGE.with_name("scenarios.html").read_bytes())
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
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 2048:
                raise ValueError
            data = json.loads(self.rfile.read(size))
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
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 2048:
                raise ValueError
            data = json.loads(self.rfile.read(size))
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
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 4096:
                raise ValueError
            data = json.loads(self.rfile.read(size))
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

    def do_POST(self):
        if self.path == "/why/test" and self.headers.get("Content-Type") == "application/json":
            return self.why()
        if self.path in ("/sim/start", "/sim/advance", "/sim/auto", "/sim/new", "/sim/event", "/sim/events", "/sim/thieves", "/sim/compare"):
            try:
                size = int(self.headers.get("Content-Length", 0))
                if self.headers.get("Content-Type") != "application/json" or not 0 < size <= 4096:
                    raise ValueError
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError
            except ValueError:
                return self.reply({"error": "Expected a JSON object up to 4096 bytes."}, 400)
            try:
                return self.reply(simulate(self.path, data))
            except ValueError as exc:
                return self.reply({"error": str(exc)}, 400)
        if self.path == "/unload" and self.headers.get("Content-Type") == "application/json":
            if not lock.acquire(False):
                return self.reply({"error": "Wait for the current reply before unloading."}, 409)
            try:
                runner.stop()
                return self.reply({"unloaded": True})
            finally:
                lock.release()
        if self.path in ("/world", "/votes") and self.headers.get("Content-Type") == "application/json":
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 4096:
                    raise ValueError
                data = json.loads(self.rfile.read(size))
                if self.path == "/world":
                    return self.reply(world.snapshot(change=data))
                fatigue = data["fatigue"]
                if type(fatigue) is not int or not 0 <= fatigue <= 100:
                    raise ValueError
                state = world.snapshot()
                return self.reply(world.votes(state, fatigue, data["mission"], data["actor"], data["target"], seed=state["seed"]))
            except world.StaleState:
                return self.reply({"error": "World changed. Reload before editing."}, 409)
            except (ValueError, KeyError, TypeError):
                return self.reply({"error": "Invalid character, action or value."}, 400)
        if self.path == "/preview" and self.headers.get("Content-Type") == "application/json":
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 512:
                    raise ValueError
                data = json.loads(self.rfile.read(size))
                return self.reply(evaluate(data["group"], data["values"]))
            except (ValueError, KeyError, TypeError):
                return self.reply({"error": "Invalid preview inputs"}, 400)
        if self.path == "/speak" and self.headers.get("Content-Type") == "application/json":
            return self.speak()
        if self.path == "/ask" and self.headers.get("Content-Type") == "application/json":
            return self.ask()
        if self.path != "/decide" or self.headers.get("Content-Type") != "application/json":
            return self.send_error(400)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 512:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            fatigue = data["fatigue"]
            mission = data.get("mission", "patrol")
            if mission not in MISSIONS:
                raise ValueError
            session = data.get("session", "default")
            if not isinstance(session, str) or not 1 <= len(session) <= 48:
                raise ValueError
            if type(fatigue) is not int or not 0 <= fatigue <= 100:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            return self.reply({"error": "Expected fatigue from 0 to 100."}, 400)
        if not lock.acquire(False):
            return self.reply({"error": "Another test is running. Try again shortly."}, 409)
        try:
            items = discover()
            key = data.get("model")
            if not isinstance(key, str) or key not in items:
                return self.reply({"error": "Model unavailable. Refresh the list and select a model."}, 400)
            model = items[key]
            session = (session, key)
            start = monotonic()
            base = runner.endpoint(model)
            saved = world.snapshot()
            fatigue = max(fatigue, saved["characters"]["Knight"]["fatigue"])
            state = {0: "fully rested", 100: "exhausted"}.get(
                fatigue, f"at {fatigue}/100 fatigue (0 is fully rested, 100 is exhausted)")
            history = sessions.setdefault(session, deque(maxlen=4))
            sessions.move_to_end(session)
            if len(sessions) > 64:
                sessions.popitem(last=False)
            votes = world.votes(saved, fatigue, mission, seed=saved["seed"])
            result = decide(model.name, state, history, fatigue, mission, votes, saved,
                            base=base, token=runner.token)
            result["model"] = model.label
            result["revision"] = saved["revision"]
            result.update(seconds=round(monotonic() - start, 2), fatigue=fatigue)
            history.append(result.copy())
        except ModelError as exc:
            return self.reply({"error": str(exc)}, 502)
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            self.log_error("Model request failed")
            return self.reply({"error": "No valid reply from the selected model. Check the server log or select another model."}, 502)
        finally:
            lock.release()
        self.reply(result)


if __name__ == "__main__":
    def shutdown(*_):
        raise SystemExit

    signal.signal(signal.SIGTERM, shutdown)
    world.init(minute=world.START)
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    print("Campfire is ready: http://127.0.0.1:8765/ (Ctrl+C to stop)", flush=True)
    server.serve_forever()
