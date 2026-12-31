"""SQLite owns character state. Each operation works on one directed graph snapshot."""
from contextlib import closing
from dataclasses import asdict
import hashlib
import json
import secrets
from pathlib import Path
import sqlite3
import tempfile
from time import strftime

import networkx as nx

from actions import food, money, potion, sleeping

from characters.attributes import DEFAULTS, GROUPS, RELATIONS, TEXT, modifiers
from characters.layers import LONG, learn
from characters.personalities import WIZARD, KNIGHT, MISSIONS, Personality, evaluate

DB = Path(__file__).with_name("campfire.sqlite3")
# Everyone begins rested, so a new game begins in the morning.
START = sleeping.DAWN*60
PROFILES = {
    "Wizard": WIZARD, "Knight": KNIGHT,
    "Cleric": Personality("Patient healer", 20, 45, 5, 22),
    "Ranger": Personality("Bold adventurer", 10, 15, 40, 15),
}
TRAITS = tuple(DEFAULTS)
BONDS = tuple(RELATIONS)
# The selected actor experiences the event. Only that actor's outlook changes.
EVENTS = {
    "rest": ("rested at camp with", {"fatigue": -40, "energy": 30, "sleepiness": -40,
                                    "stress": -10, "pain": -5, "health": 10}),
    "rescued": ("was rescued by", {"trust": 20, "friendship": 12, "mood": 10, "gratitude": 25, "respect": 10}),
    "betrayed": ("was betrayed by", {"trust": -30, "resentment": 30, "mood": -15, "anger": 25, "sadness": 15}),
    "struck": ("was slapped by", {"trust": -20, "resentment": 25, "mood": -15, "anger": 25, "sadness": 10, "pain": 10}),
    "repair": ("accepted an apology from", {"trust": 5, "resentment": -15, "anger": -15}),
    "failure": ("failed a quest with", {"confidence": -12, "mood": -15, "stress": 12, "sadness": 10, "energy": -10}),
    "success": ("completed a quest with", {"confidence": 10, "mood": 12, "trust": 5, "stress": -10, "hope": 10, "sadness": -10}),
    "help": ("helped villagers with", {"mood": 12, "friendship": 4, "happiness": 10, "motivation": 8}),
}


class StaleState(Exception):
    pass


def migrate_names(db):
    """Rename the original roster atomically, preserving user-authored profile text."""
    for old, role in (("Lumi", "Wizard"), ("Bram", "Knight"), ("Kai", "Cleric"), ("Yayo", "Ranger")):
        updated = db.execute("UPDATE characters SET name=? WHERE name=?", (role, old))
        if updated.rowcount:
            db.execute("UPDATE relations SET source=? WHERE source=?", (role, old))
            db.execute("UPDATE relations SET target=? WHERE target=?", (role, old))
            db.execute("UPDATE journal SET actor=? WHERE actor=?", (role, old))
            db.execute("UPDATE journal SET target=? WHERE target=?", (role, old))
            db.execute("UPDATE journal SET note=replace(note,?,?) WHERE instr(note,?)",
                       (old, role, old))


def init(path=DB, minute=0):
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL UNIQUE, minute INTEGER NOT NULL, kind TEXT NOT NULL,
            actor TEXT NOT NULL, location TEXT NOT NULL, target TEXT, done INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS observations(id INTEGER PRIMARY KEY, observer TEXT NOT NULL,
            event_id TEXT NOT NULL, minute INTEGER NOT NULL, source TEXT NOT NULL, kind TEXT NOT NULL,
            subject TEXT NOT NULL, other TEXT, place TEXT NOT NULL, fact TEXT NOT NULL,
            UNIQUE(observer,event_id,kind));
        CREATE INDEX IF NOT EXISTS pending_events ON events(actor,kind) WHERE done=0;
        CREATE INDEX IF NOT EXISTS by_observer ON observations(observer,kind,minute);
        CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS characters(name TEXT PRIMARY KEY, profile TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS relations(source TEXT, target TEXT, bond TEXT NOT NULL,
            PRIMARY KEY(source,target), CHECK(source <> target));
        CREATE TABLE IF NOT EXISTS journal(id INTEGER PRIMARY KEY, actor TEXT, target TEXT,
            note TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
        db.execute("""CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY AUTOINCREMENT, minute INTEGER NOT NULL,
            actor TEXT NOT NULL, kind TEXT NOT NULL, asked TEXT NOT NULL, result TEXT NOT NULL)""")
        db.execute("INSERT OR IGNORE INTO meta VALUES ('seed', ?)", (secrets.token_hex(16),))
        db.execute("INSERT OR IGNORE INTO meta VALUES ('minute', ?)", (str(minute),))
        db.execute("INSERT OR IGNORE INTO meta VALUES ('autonomous', '0')")
        db.execute("INSERT OR IGNORE INTO meta VALUES ('food', ?)", (food.START,))
        migrate_names(db)
        for name, profile in PROFILES.items():
            attrs = {**DEFAULTS, **dict.fromkeys(TEXT, ""), **asdict(profile), "experience": 0, "potions": potion.START}
            attrs.pop("voice")
            db.execute("INSERT OR IGNORE INTO characters VALUES (?,?)", (name, json.dumps(attrs)))
            for other in PROFILES.keys() - {name}:
                db.execute("INSERT OR IGNORE INTO relations VALUES (?,?,?)",
                           (name, other, json.dumps(RELATIONS | {"grievances": 0})))
        # Merge missing keys only. Existing field values and journal revisions win.
        for table, column, defaults in [
            ("characters", "profile", {**DEFAULTS, **dict.fromkeys(TEXT, ""), "experience": 0, "harm": 0, "location": "camp", "coins": money.START, "bandages": 0, "medicine": 0, "potions": 0, "illness": 0, "trinkets": 0, "grief": 0}),
            ("relations", "bond", RELATIONS | {"grievances": 0}),
        ]:
            rows = db.execute(f"SELECT rowid, {column} FROM {table}").fetchall()
            for rowid, raw in rows:
                saved = json.loads(raw)
                if table == "characters" and "core" not in saved:
                    attrs = defaults | saved
                    saved["core"] = {key: attrs[key] for key in LONG}
                elif not defaults.keys() - saved.keys():
                    continue
                # Saves from before grievances were counted can still accept one apology.
                if table == "relations" and saved.get("resentment", 0) > 0:
                    saved.setdefault("grievances", 1)
                db.execute(f"UPDATE {table} SET {column}=? WHERE rowid=?",
                           (json.dumps(defaults | saved), rowid))


def new_game(path=DB):
    """Back up the save, then replace everything in it at once. Return the backup's path."""
    path = Path(path)
    folder = path.with_name("backups")
    folder.mkdir(exist_ok=True)
    stem, n = f"{path.stem}-{strftime('%Y%m%d-%H%M%S')}", 1
    backup = folder / f"{stem}.sqlite3"
    while backup.exists():
        n += 1
        backup = folder / f"{stem}-{n}.sqlite3"
    with tempfile.TemporaryDirectory() as tmp:
        fresh = Path(tmp) / "fresh.sqlite3"
        init(fresh, START)
        with closing(sqlite3.connect(path)) as db:
            db.execute("ATTACH ? AS fresh", (str(fresh),))
            with db:
                # Writers wait from here on, so the backup is exactly what gets replaced.
                db.execute("BEGIN IMMEDIATE")
                with closing(sqlite3.connect(path)) as old, closing(sqlite3.connect(backup)) as copy:
                    old.backup(copy)
                    if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                        raise OSError("The backup could not be verified.")
                tables = [row[0] for row in db.execute(
                    "SELECT name FROM fresh.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
                for table in tables:
                    columns = ",".join(row[1] for row in db.execute(f"PRAGMA fresh.table_info({table})"))
                    db.execute(f"DELETE FROM main.{table}")
                    db.execute(f"INSERT INTO main.{table}({columns}) SELECT {columns} FROM fresh.{table}")
    return backup


def load(db):
    graph = nx.DiGraph()
    for name, profile in db.execute("SELECT * FROM characters ORDER BY rowid"):
        graph.add_node(name, **json.loads(profile))
    for source, target, bond in db.execute("SELECT * FROM relations"):
        graph.add_edge(source, target, **json.loads(bond))
    return graph


def apply(graph, data):
    actor, target = data["actor"], data["target"]
    if not graph.has_edge(actor, target):
        raise ValueError
    node, edge = graph.nodes[actor], graph[actor][target]
    kind = data["kind"]
    if kind == "edit":
        edits = data["values"]
        if not isinstance(edits, dict) or not edits:
            raise ValueError
        for key, value in edits.items():
            if key in TEXT:
                if not isinstance(value, str) or len(value) > 120:
                    raise ValueError
                node[key] = value.strip()
                continue
            if key not in TRAITS + BONDS or type(value) is not int or not 0 <= value <= 100:
                raise ValueError
            if key == "resentment" and value > edge[key]:
                edge["grievances"] = max(1, edge["grievances"])
            if key in LONG:
                node["core"][key] = value
            (node if key in TRAITS else edge)[key] = value
        return f"{actor} → {target} · edited " + ", ".join(edits)
    verb, changes = EVENTS[kind]
    changes = changes.copy()
    changes["familiarity"] = 1
    if kind in ("betrayed", "struck"):
        edge["grievances"] += 1
    if kind == "repair":
        # Each grievance accepts one apology. Extra apologies change nothing.
        if not edge["grievances"]:
            return f"{actor} has no open grievance with {target} · apology changed nothing"
        edge["grievances"] -= 1
        changes["resentment"] -= round((node["forgivingness"]-50)/5)
    if kind in ("success", "failure"):
        node["experience"] += 1 if kind == "failure" else -1
        if abs(node["experience"]) >= 3:
            changes["caution"] = 2 if node["experience"] > 0 else -2
            node["experience"] = 0
    if kind in ("betrayed", "rescued"):
        node["harm"] += 1 if kind == "betrayed" else -1
        if abs(node["harm"]) >= 3:
            amount = 2 if node["harm"] > 0 else -2
            changes.update(caution=amount, forgivingness=-amount)
            node["harm"] = 0
    effects = []
    for key, delta in changes.items():
        if key in LONG:
            effects.append(f"{key} {learn(node, key, delta):+d}")
            continue
        values = node if key in TRAITS else edge
        old = values[key]
        values[key] = max(0, min(100, old + delta))
        effects.append(f"{key} {values[key]-old:+d}")
    return f"{actor} {verb} {target} · " + ", ".join(effects)


def apply_change(db, graph, change, event_id=None):
    a, b = change["actor"], change["target"]
    kind = change["kind"]
    remember = kind in EVENTS and kind != "rest" and (kind != "repair" or graph[a][b]["grievances"])
    before = dict(graph.nodes[a])
    note = apply(graph, change)
    db.execute("UPDATE characters SET profile=? WHERE name=?", (json.dumps(graph.nodes[a]), a))
    db.execute("UPDATE relations SET bond=? WHERE source=? AND target=?",
               (json.dumps(graph[a][b]), a, b))
    revision = db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)",
                          (a, b, note)).lastrowid
    from simulation.reviews import changed
    changed(db, a, before, graph.nodes[a])
    if remember:
        from simulation.perception import record
        from simulation.clock import Clock
        from simulation.events import Event
        record(db, Event(event_id or f"journal:{revision}", Clock(db).minute, change["kind"],
                         a, graph.nodes[a]["location"], b))
    return revision


def snapshot(path=DB, change=None):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE" if change is not None else "BEGIN")
        revision = db.execute("SELECT COALESCE(MAX(id),0) FROM journal").fetchone()[0]
        graph = load(db)
        if change is not None:
            if type(change["revision"]) is not int or change["revision"] != revision:
                raise StaleState
            revision = apply_change(db, graph, change)
        notes = [dict(id=i, note=n, created=t) for i,n,t in db.execute(
            "SELECT id,note,created FROM journal ORDER BY id DESC LIMIT 25")]
        seed = db.execute("SELECT value FROM meta WHERE key='seed'").fetchone()[0]
        return {"seed": seed, "revision": revision, "characters": dict(graph.nodes(data=True)),
                "edges": nx.to_dict_of_dicts(graph), "journal": notes,
                "traits": TRAITS, "bonds": BONDS, "groups": GROUPS, "text": TEXT}


def impulse(seed, voter, partner, mission, attrs, bond):
    traits = {key: attrs[key] for key in TRAITS if key != "fatigue"}
    bonds = {key: bond[key] for key in BONDS}
    data = json.dumps([seed, voter, partner, mission, traits, bonds], sort_keys=True)
    return int(hashlib.sha256(data.encode()).hexdigest(), 16) % 11 - 5


def votes(world, fatigue, mission, a="Wizard", b="Knight", seed=None):
    result = {}
    if a == b:
        raise ValueError
    tired = max((b, a), key=lambda n: world["characters"][n]["fatigue"])
    if world["characters"][tired]["fatigue"] <= fatigue:
        tired = b
    else:
        fatigue = world["characters"][tired]["fatigue"]
    for name, other in ((a,b),(b,a)):
        attrs = world["characters"][name]
        bond = world["edges"][name][other]
        profile = Personality(PROFILES[name].voice, **{k: attrs[k] for k in ("caution", "compassion", "pride", "duty")})
        social = round((bond["trust"]-50)/4 + (bond["friendship"]-50)/5 - bond["resentment"]/3)
        morale = round((attrs["confidence"]-50)/3 + (attrs["mood"]-50)/6)
        roll = 0 if seed is None else impulse(seed, name, other, mission, attrs, bond)
        result[name.lower()] = evaluate(profile, MISSIONS[mission], fatigue,
                                       social=social, morale=morale, tired=tired,
                                       modifiers=modifiers(attrs, bond, mission), roll=roll)
        if attrs["health"] == 0 or attrs["energy"] == 0:
            result[name.lower()] = {"vote": "rest", "reason": f"{name} has no health or energy left.",
                                    "cause": "health" if attrs["health"] == 0 else "energy"}
    return result
