"""Local-only party invitation test bench."""
import json
from collections import OrderedDict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from time import monotonic
from urllib.request import urlopen

import world
from scenarios import suite, evaluate
from personalities import MISSIONS
from check_model import BASE, decide

MODEL = "npc-9b"
PAGE = Path(__file__).with_name("dashboard.html")
lock = Lock()
sessions = OrderedDict()


class Handler(BaseHTTPRequestHandler):
    def reply(self, data, status=200):
        page = isinstance(data, bytes)
        body = data if page else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if page else "application/json") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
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
            try:
                with urlopen(BASE + "/models", timeout=3) as response:
                    online = any(m["id"] == MODEL for m in json.load(response)["data"])
            except (OSError, ValueError, KeyError):
                online = False
            return self.reply({"online": online, "model": MODEL})
        self.send_error(404)

    def do_POST(self):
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
                return self.reply(world.votes(state, fatigue, data["mission"], data["actor"], data["target"]))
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
        if self.path != "/decide" or self.headers.get("Content-Type") != "application/json":
            return self.send_error(400)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 128:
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
            start = monotonic()
            saved = world.snapshot()
            fatigue = max(fatigue, saved["characters"]["Knight"]["fatigue"])
            state = {0: "fully rested", 100: "exhausted"}.get(
                fatigue, f"at {fatigue}/100 fatigue (0 is fully rested, 100 is exhausted)")
            history = sessions.setdefault(session, deque(maxlen=4))
            sessions.move_to_end(session)
            if len(sessions) > 64:
                sessions.popitem(last=False)
            votes = world.votes(saved, fatigue, mission)
            result = decide(MODEL, state, history, fatigue, mission, votes, saved)
            result["revision"] = saved["revision"]
            result.update(seconds=round(monotonic() - start, 2), fatigue=fatigue)
            history.append(result.copy())
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            self.log_error("Model request failed")
            return self.reply({"error": "No valid reply. Check vLLM on port 8000 and try again."}, 502)
        finally:
            lock.release()
        self.reply(result)


if __name__ == "__main__":
    world.init()
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
