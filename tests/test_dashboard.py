import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path
from threading import Barrier, Thread
from unittest.mock import MagicMock, Mock, patch

import dashboard
import world
from models import agent
from simulation.events import Event
from simulation.knowledge import share
from simulation.perception import record


class Simulation(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db = Path(folder.name) / "save.db"
        self.enterContext(patch.object(world, "DB", db))
        world.init(db)
        self.server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.Handler)
        self.addCleanup(self.server.server_close)
        thread = Thread(target=self.server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def request(self, path, data=None):
        conn = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            if data is None:
                conn.request("GET", path)
            else:
                conn.request("POST", path, json.dumps(data), {"Content-Type": "application/json"})
            response = conn.getresponse()
            body = response.read()
            return response.status, body if path in ("/simulation", "/live", "/knowledge", "/why", "/cases", "/decisions", "/compare", "/words.js") else json.loads(body)
        finally:
            conn.close()

    def start(self):
        return self.request("/sim/start", dict(actor="Wizard", kind="study"))

    def test_compare(self):
        self.assertIn(b"Compare two runs", self.request("/compare")[1])
        self.assertIn(b"doingWords", self.request("/words.js")[1])
        before = self.request("/sim")[1]
        status, result = self.request("/sim/compare", dict(change=dict(event="storm"), days=1, rolls=False))
        self.assertEqual((status, result["ended"]-result["begun"]), (200, 1440))
        self.assertEqual(self.request("/sim")[1], before)
        for data in (dict(days=1), dict(change=dict(event="flood"), days=1, rolls=False), dict(change=None, days=[], rolls=False)):
            self.assertEqual(self.request("/sim/compare", data)[0], 400)
        with dashboard.compare_lock:
            self.assertIn("still running", self.request("/sim/compare", dict(change=dict(event="storm"), days=1, rolls=False))[1]["error"])

    def test_first_notice_of_theft(self):
        from simulation import theft
        with closing(sqlite3.connect(world.DB)) as db, db:
            theft.take(db, 0, "Knight", "Wizard", 1)
            self.assertIsNone(dashboard.overview(db)["noticed_theft"])
            theft.notice(db, "Wizard", 5)
            theft.notice(db, "Wizard", 10)
            found = dashboard.overview(db)["noticed_theft"]
            self.assertEqual(found["minute"], 5)
            self.assertIn("stolen from Wizard", found["fact"])

    def test_quest_invitations(self):
        info = self.request("/sim/event", {"kind":"quest"})[1]["quest"]["invite"]
        stamp = dict(quest=info["quest"], revision=0)
        data = stamp | dict(members=["Wizard", "Knight"], bonus=10)
        for bad in (data | dict(bonus=True), data | dict(members=["Wizard"]), data | dict(leader="Wizard")):
            self.assertEqual(self.request("/sim/invite", bad)[0], 400)
        self.assertEqual(self.request("/sim/agree", stamp)[0], 400)
        status, reply = self.request("/sim/invite", data)
        self.assertEqual(status, 200)
        self.assertEqual(reply["quest"]["invite"]["revision"], 1)
        self.assertEqual(self.request("/sim/invite", data)[0], 400)

    def test_events(self):
        state = self.request("/sim")[1]
        self.assertEqual((state["weather"], state["events"]), (None, False))
        self.assertTrue(self.request("/sim/events", {"on": True})[1]["events"])
        self.assertEqual(self.request("/sim/event", {"kind": "storm"})[1]["weather"], "clouds")
        self.assertEqual(self.request("/sim/event", {"kind": "storm"})[0], 400)
        self.assertIn("argued", " ".join(self.request("/sim/event", {"kind": "quarrel"})[1]["journal"]))
        sick = self.request("/sim/event", {"kind": "sickness"})[1]["characters"]
        self.assertEqual(sorted(c["illness"] for c in sick), [0, 0, 0, 60])
        self.assertEqual(self.request("/sim/event", {"kind": "sickness"})[0], 400)
        for path, data in (("/sim/event", {}), ("/sim/event", {"kind": "flood"}), ("/sim/events", {"on": 1})):
            self.assertEqual(self.request(path, data)[0], 400)
        # The next finish is an activity, never the weather.
        self.assertEqual(self.request("/sim/advance", {"to": "next"})[0], 400)
        self.request("/sim/start", dict(actor="Wizard", kind="study"))
        state = self.request("/sim/advance", {"to": "next"})[1]
        self.assertEqual([e["kind"] for e in state["finished"]], ["study"])
        self.assertEqual(state["weather"], "storm")

    def test_new_game(self):
        def dump(path):
            with closing(dashboard.sqlite3.connect(path)) as db:
                return list(db.iterdump())

        self.start()
        self.request("/sim/advance", dict(minutes=600))
        world.snapshot(world.DB, dict(kind="edit", actor="Wizard", target="Knight", values=dict(trust=3, caution=99),
                                      revision=world.snapshot(world.DB)["revision"]))
        before = dump(world.DB)
        for data in ({}, {"confirm": 1}, {"confirm": False}, {"confirm": True, "extra": 1}):
            self.assertEqual(self.request("/sim/new", data)[0], 400)
        with patch("world.init", side_effect=OSError("disk full")):
            status, reply = self.request("/sim/new", {"confirm": True})
        self.assertEqual(status, 400)
        self.assertIn("unchanged", reply["error"])
        self.assertEqual(dump(world.DB), before)
        status, state = self.request("/sim/new", {"confirm": True})
        self.assertEqual((status, state["minute"], state["journal"], state["next"]), (200, world.START, [], None))
        saved = world.snapshot(world.DB)
        self.assertEqual((saved["characters"]["Wizard"]["caution"], saved["edges"]["Wizard"]["Knight"]["trust"]), (30, 50))
        self.assertEqual(dump(world.DB.parent / state["backup"]), before)
        second = self.request("/sim/new", {"confirm": True})[1]["backup"]
        self.assertNotEqual(second, state["backup"])
        self.assertEqual(self.start()[0], 200)

    def test_speak(self):
        def ask(**changes):
            case = dict(group="State awareness", values=["Wizard", 80, 20, 0, 0, 0, 50, 100], question="Hi?", model="none") | changes
            conn = HTTPConnection(*self.server.server_address, timeout=5)
            self.addCleanup(conn.close)
            conn.request("POST", "/speak", json.dumps(case), {"Content-Type": "application/json"})
            response = conn.getresponse()
            return response.status, json.loads(response.read())["error"]

        self.assertIn("Model unavailable", ask()[1])
        for bad in (dict(question=" "), dict(question="x"*201), dict(group="Growth"), dict(values=["Wizard"]), dict(model=[])):
            status, error = ask(**bad)
            self.assertEqual(status, 400)
            self.assertIn("Check the inputs", error)

    def test_ask_anyone(self):
        model = Mock(label="Test model")
        model.name = "test"
        spoken = Mock(return_value=dict(line="Fine.", unknown=[]))
        with patch.object(dashboard, "discover", return_value={"m": model}), patch.object(dashboard, "speak", spoken), \
                patch.object(dashboard.runner, "endpoint", return_value="http://unused"):
            for name in world.PROFILES:
                status, data = self.request("/ask", dict(actor=name, question=" Hi? ", model="m"))
                self.assertEqual((status, data["actor"], data["line"]), (200, name, "Fine."))
                self.assertEqual(spoken.call_args.args[1:4], (name, data["layers"], "Hi?"))
                self.assertIn("Situation", data["layers"])
            for bad in (dict(actor="Nobody"), dict(question=" "), dict(question="x"*201), dict(model="none"), dict(model=[])):
                self.assertEqual(self.request("/ask", dict(actor="Wizard", question="Hi?", model="m") | bad)[0], 400)
            with closing(sqlite3.connect(world.DB)) as db, db:
                db.execute("INSERT INTO events(event_id,minute,kind,actor,location,done) VALUES ('sleep:Wizard:0',480,'sleep','Wizard','camp',0)")
            status, data = self.request("/ask", dict(actor="Wizard", question="Hi?", model="m"))
            self.assertEqual(status, 400)
            self.assertIn("asleep", data["error"])

    def test_art(self):
        def get(path):
            conn = HTTPConnection(*self.server.server_address, timeout=5)
            self.addCleanup(conn.close)
            conn.request("GET", path)
            response = conn.getresponse()
            return response.status, response.headers["Content-Type"], response.read()

        for name in world.PROFILES:
            for pose in ("", "-rest"):
                status, kind, image = get(f"/art/{name.lower()}{pose}.png")
                self.assertEqual((status, kind, image[:8]), (200, "image/png", b"\x89PNG\r\n\x1a\n"))
        poses = [f"-walk-{i}" for i in range(1, 5)]
        made = [name.lower()+pose for name in world.PROFILES for pose in [*poses, "-sit"]]
        for name in [*made, "bandit", "wolf", "traveler", *(foe+kind for foe in ("bandit", "wolf") for kind in ("-turns", "-fight")), *(name.lower()+kind for name in world.PROFILES for kind in ("-turns", "-poses", "-fight", "-bed", "-moves")), *(f"{place}-{kind}" for place in ("camp", "inn", "guestroom", "market", "library", "training", "forest", "deepforest", "waterfall", "river", "quarry", "mine", "ruins", "road") for kind in ("day", "night", "dim", "depth"))]:
            self.assertEqual(get(f"/art/{name}.png")[0], 200, name)
        # The effects of pixelfx are modules, which a browser only runs as JavaScript.
        for path in ("/spells.js", "/pixelfx/core/index.js", "/pixelfx/fx/holy/_lib.js", "/pixelfx/fx/holy/heal.js", "/pixelfx/fx/melee/sword-slash.js", "/pixelfx/fx/arcane/mana-burst.js"):
            status, kind, _ = get(path)
            self.assertEqual((status, kind.split(";")[0]), (200, "text/javascript"), path)
        for path in ("/art/nobody.png", "/art/../world.png", "/art/..%2fworld.png", "/art/", "/pixelfx/../stage.js", "/pixelfx/LICENSE", "/pixelfx/core/nothing.js"):
            self.assertEqual(get(path)[0], 404)

    def test_scene(self):
        conn = HTTPConnection(*self.server.server_address, timeout=5)
        self.addCleanup(conn.close)
        for name, inside in (("scene", b"paintIcon"), ("nav", b"Scenario Lab"), ("tree", b"function branch"), ("effects", b"paintSigns"), ("places", b"STAGES"), ("stage", b"showState"), ("moments", b"pickMoments"), ("sound", b"AudioContext")):
            conn.request("GET", f"/{name}.js")
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers.get_content_type(), "text/javascript")
            self.assertIn(inside, response.read())

    def test_chats_during_a_long_step(self):
        def chat(db, name, minute, other):
            with db:
                db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("talk:"+name, json.dumps(dict(minute=minute, say="Hello", other=other))))

        with closing(sqlite3.connect(world.DB)) as db:
            chat(db, "Cleric", 0, "Ranger")
        advance = dashboard.activities.advance

        def talking(db, target, mind):
            chat(db, "Wizard", 20, "Knight")
            chat(db, "Knight", 20, "Wizard")
            return advance(db, target, mind)

        with patch.object(dashboard.activities, "advance", talking):
            state = self.request("/sim/advance", dict(minutes=60))[1]
        self.assertEqual(state["talked"], {"Wizard": "Knight", "Knight": "Wizard"})
        self.assertFalse(any(c["chatting"] for c in state["characters"]))
        self.assertEqual(self.request("/sim/advance", dict(minutes=60))[1]["talked"], {})

    def test_page_and_state(self):
        status, page = self.request("/simulation")
        self.assertEqual(status, 200)
        self.assertIn(b"Next finish", page)
        self.assertIn(b'id="play"', page)
        status, state = self.request("/sim")
        self.assertEqual(status, 200)
        self.assertEqual(state["minute"], 0)
        self.assertIsNone(state["next"])
        self.assertEqual(state["journal"], [])
        self.assertEqual([c["name"] for c in state["characters"]], list(world.PROFILES))
        wizard = state["characters"][0]
        self.assertIsNone(wizard["activity"])
        self.assertEqual(wizard["options"], ["study", "train", "gather", "work", "drink potion", "play dice", "make music"])
        self.assertEqual(state["food"], 6)
        for key in "hunger fatigue energy sleepiness stress pain confidence motivation health mood".split():
            self.assertEqual(wizard[key], world.DEFAULTS[key])

    def test_everyone_comes_with_what_a_model_would_be_told(self):
        for person in self.request("/sim")[1]["characters"]:
            with closing(sqlite3.connect(world.DB)) as db:
                layers, _ = agent.notes(db, person["name"])
            groups = {part["group"] for part in person["notes"]}
            self.assertEqual(groups, {"State", "Situation", "Memory and people"})
            told = " ".join(fact for part in person["notes"] for fact in part["facts"])
            for fact in layers["Situation"]:
                self.assertIn(fact.split(". ")[0], told)

    def test_the_first_page_is_the_simulation_and_the_old_pages_are_gone(self):
        def get(path):
            conn = HTTPConnection(*self.server.server_address, timeout=5)
            self.addCleanup(conn.close)
            conn.request("GET", path)
            response = conn.getresponse()
            return response.status, response.read()

        self.assertEqual(get("/"), get("/simulation"))
        self.assertEqual(get("/graph")[0], 404)
        self.assertEqual(get("/style.css")[0], 200)
        for page in dashboard.PAGES:
            text = get(page)[1]
            self.assertIn(b'href="/style.css"', text)
            # The live tree is a popup of the simulation, not a page of the menu.
            if page == "/live":
                continue
            self.assertIn(b'src="/nav.js"', text)
            self.assertIn(f"'{page}'".encode(), get("/nav.js")[1])

    def test_offer_help_in_the_lab(self):
        def ask(*values):
            data = dict(group="Helping", values=list(values), talk=True, model="m")
            with patch.object(dashboard, "discover", return_value={"m": Mock(label="M")}), \
                    patch.object(dashboard, "runner"), patch.object(dashboard, "chat", return_value=dict(lines=[])) as chat:
                return self.request("/speak", data)[0], chat.call_args
        status, call = ask("Cleric", "Wizard", "Friend", "Tired", "Never")
        self.assertEqual((status, call.kwargs, call.args[1:3]), (200, dict(aid="feed"), ("Cleric", "Wizard")))
        self.assertEqual(ask("Cleric", "Wizard", "Friend", "Fine", "Never"), (400, None))

    def test_knowledge(self):
        self.assertIn(b"Who knows what", self.request("/knowledge")[1])
        with sqlite3.connect(world.DB) as db:
            record(db, Event("x", 0, "betrayed", "Wizard", "camp", "Knight"))
            db.execute("DELETE FROM observations WHERE observer IN ('Cleric','Ranger') AND kind='betrayed'")
            key, = db.execute("SELECT id FROM observations WHERE observer='Wizard' AND kind='betrayed'").fetchone()
            share(db, "Wizard", "Cleric", key, 0, "camp")
        db.close()
        status, state = self.request("/minds")
        self.assertEqual(status, 200)
        self.assertEqual(state["news"][0]["text"], "Knight betrayed Wizard")
        self.assertEqual(state["news"][0]["known"], {"Wizard": "was part of it", "Knight": "was part of it", "Cleric": "told by Wizard"})
        self.assertEqual([(l["how"], l["by"]) for l in state["minds"]["Cleric"]["links"]], [("told", "Wizard")])
        self.assertEqual(state["minds"]["Ranger"]["links"], [])

    def test_why(self):
        self.assertIn(b"Why this choice?", self.request("/why")[1])
        self.assertEqual(self.request("/why/Wizard"), (200, []))
        notes = "You are Wizard.\nYour own notes, the only things you know:\nBody: very hungry, tired\n\nDecide."
        asked = dict(model="m", key="m", label="M", system=notes, user="What you can do now:\n- eat@camp: eat\n- wait: wait", temp=.6, limit=9,
                     schema=dict(type="object", required=["choice", "say"], properties=dict(choice=dict(enum=["eat@camp", "wait"]), say={})))
        with closing(sqlite3.connect(world.DB)) as db, db:
            agent.record(db, 5, "Wizard", "decide", asked, dict(choice="eat@camp", thought="I am hungry.", say="Food!"))
        saved, = self.request("/why/Wizard")[1]
        self.assertEqual([(p["key"], p["mentioned"]) for p in saved["parts"]], [("hunger", True), ("tired", False)])
        reply = lambda model, system, *_: dict(choice="eat@camp" if "hungry" in system else "wait")
        with patch.object(dashboard, "discover", return_value={"m": Mock()}) as found, patch.object(dashboard, "runner"), \
                patch.object(agent, "request", reply):
            before = self.request("/why/test", dict(id=saved["id"]))[1]["picks"]
            self.assertEqual(before, {"eat@camp": 8})
            status, result = self.request("/why/test", dict(id=saved["id"], part="hunger", before=before))
            self.assertEqual((status, result["effect"], result["before"], result["after"]), (200, "clear", 8, 0))
            self.assertEqual(self.request("/why/test", dict(id=saved["id"], part="nonsense", before=before))[0], 502)
            self.assertEqual(self.request("/why/test", dict(id=999))[0], 404)
            for bad in ({}, dict(id="1"), dict(id=1, part=3), dict(id=1, part="hunger")):
                self.assertEqual(self.request("/why/test", bad)[0], 400)
            found.return_value.clear()
            self.assertEqual(self.request("/why/test", dict(id=saved["id"]))[0], 400)

    def test_the_live_tree_hears_of_questions_and_answers(self):
        self.assertEqual(self.request("/live/start")[1]["decisions"], [])
        live, heard = dashboard.Live(), []

        def reply(request, timeout):
            heard.append(live.since(0))
            choice = json.loads(request.data)["response_format"]["json_schema"]["schema"]["properties"]["choice"]["enum"][0]
            text = json.dumps(dict(choice=choice if len(heard) > 1 else "nonsense", thought="I am tired.", say="Hm."))
            answer = MagicMock()
            answer.__enter__.return_value.read.return_value = json.dumps({"choices": [{"message": {"content": text}}]})
            return answer
        with closing(sqlite3.connect(world.DB)) as db, db, patch.object(agent, "urlopen", reply), patch.object(dashboard, "live", live):
            mind = agent.Mind("m", "http://x", None, "m", "M", live)
            picked = mind(db, "Wizard")
            asked, = heard[1]["decisions"]
            self.assertTrue(asked["thinking"] and asked["choice"] is None and asked["parts"] and asked["choices"])
            done, = live.since(asked["number"])["decisions"]
            self.assertEqual((done["choice"], done["thinking"], done["first"]), (picked["choice"], False, asked["first"]))
            self.assertEqual(live.since(done["number"])["decisions"], [])
            self.assertEqual(self.request("/live/0")[1]["decisions"], [done])
            # A run that ends in the middle of a question leaves nobody thinking.
            live(0, "Knight", "decide", agent.ASKED.last | mind.source, None)
            self.assertTrue(live.since(0)["thinking"])
            live.rest()
            self.assertEqual((live.since(0)["thinking"], len(live.since(0)["decisions"])), (False, 1))
        # After a restart the page begins with the save.
        self.assertEqual([d["choice"] for d in self.request("/live/start")[1]["decisions"]], [picked["choice"]])

    def test_advance(self):
        status, state = self.start()
        self.assertEqual(status, 200)
        self.assertEqual(state["next"], 120)
        self.assertEqual(state["characters"][0]["activity"], dict(kind="study", started=0, ends=120, target=None))
        status, state = self.request("/sim/advance", dict(minutes=180))
        self.assertEqual(status, 200)
        self.assertEqual(state["minute"], 180)
        self.assertEqual(state["finished"], [dict(actor="Wizard", kind="study", minute=120, place="library")])
        self.assertIn("Wizard study", state["journal"][0])
        self.assertIsNone(state["characters"][0]["activity"])

    def test_next(self):
        self.assertEqual(self.request("/sim/advance", dict(to="next"))[0], 400)
        self.start()
        status, state = self.request("/sim/advance", dict(to="next"))
        self.assertEqual(status, 200)
        self.assertEqual(state["minute"], 120)
        self.assertIsNone(state["next"])

    def test_errors(self):
        for minutes in (True, 0, 1441, 1.5, "30"):
            status, data = self.request("/sim/advance", dict(minutes=minutes))
            self.assertEqual(status, 400)
            self.assertTrue(data["error"])
        for kind, reason in (("rest", "infeasible"), ("study", "busy")):
            if reason == "busy":
                self.start()
            status, data = self.request("/sim/start", dict(actor="Wizard", kind=kind))
            self.assertEqual(status, 400)
            self.assertIn(reason, data["error"])

    def test_concurrent_start(self):
        gate = Barrier(2)
        def submit(kind):
            gate.wait(timeout=5)
            return self.request("/sim/start", dict(actor="Wizard", kind=kind))[0]

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(submit, ["study", "train"])), [200, 400])
        state = self.request("/sim/advance", dict(to="next"))[1]
        self.assertEqual(len(state["finished"]), 1)
        self.assertIsNone(state["next"])


class Auto(unittest.TestCase):
    def test_auto_and_next(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(world, "DB", Path(folder)/"save.db"):
            world.init(world.DB)
            for data in ({}, {"on": 1}, {"on": "true"}, {"on": True, "extra": False}):
                with self.assertRaises(ValueError):
                    dashboard.simulate("/sim/auto", data)
            with closing(dashboard.sqlite3.connect(world.DB)) as db, db:
                db.execute("UPDATE characters SET profile=json_set(profile, '$.fatigue', 80) WHERE name='Wizard'")
            dashboard.simulate("/sim/start", dict(actor="Wizard", kind="rest"))
            with patch("simulation.activities.choose", return_value=(None, {})):
                state = dashboard.simulate("/sim/auto", {"on": True})
            self.assertTrue(state["autonomous"])
            self.assertEqual(state["next"], 60)
            state = dashboard.simulate("/sim/advance", {"to": "next"})
            # Someone who waited may start and finish something before the first plan ends.
            self.assertIn(state["minute"], range(10, 61))
            self.assertTrue(state["finished"])
            self.assertFalse(dashboard.simulate("/sim/auto", {"on": False})["autonomous"])
