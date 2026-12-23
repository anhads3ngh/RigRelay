"""Local, simulation-only telemetry collector. Python 3.10+."""
import argparse
import json
import math
import random
import sqlite3
import time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings(
 rig TEXT, ts INTEGER, kpa REAL, rpm REAL, flow REAL, flag TEXT,
 PRIMARY KEY(rig,ts));
CREATE TABLE IF NOT EXISTS rejects(
 id INTEGER PRIMARY KEY, reason TEXT, payload TEXT);
"""
RIGS = ("R01", "R02")
LIMIT = 18000  # arbitrary demo marker, no operational meaning


def normalize(row):
    if not isinstance(row, dict) or row.get("rig") not in RIGS:
        raise ValueError("unknown rig")
    stamp = row.get("ts")
    if type(stamp) is not int or not 0 < stamp <= int(time.time()) + 5:
        raise ValueError("invalid unix time")
    factor = {"kPa": 1, "bar": 100}.get(str(row.get("unit")))
    if not factor:
        raise ValueError("invalid unit")
    values = [row.get(k) for k in ("pressure", "rpm", "flow")]
    if not all(type(v) in (float, int) and 0 <= v <= 1e7 for v in values):
        raise ValueError("invalid measurement")
    pressure, rpm, flow = values
    kpa = round(pressure * factor, 2)
    return row["rig"], stamp, kpa, rpm, flow, "HIGH" if kpa >= LIMIT else "OK"


def ingest(db, rows):
    counts = dict(saved=0, replayed=0, rejected=0)
    with db:
        for row in rows:
            try:
                point = normalize(row)
                if db.execute("INSERT OR IGNORE INTO readings VALUES(?,?,?,?,?,?)",
                              point).rowcount:
                    counts["saved"] += 1
                else:
                    prior = db.execute("SELECT * FROM readings WHERE rig=? AND ts=?",
                                       point[:2]).fetchone()
                    if tuple(prior) != point:
                        raise ValueError("conflicting replay")
                    counts["replayed"] += 1
            except ValueError as exc:
                db.execute("INSERT INTO rejects(reason,payload) VALUES(?,?)",
                           (str(exc), json.dumps(row)))
                counts["rejected"] += 1
    return counts


def snapshot(db, rig):
    rows = db.execute("SELECT * FROM readings WHERE rig=? ORDER BY ts DESC LIMIT 120",
                      (rig,)).fetchall()
    reasons = dict(db.execute("SELECT reason,count(*) FROM rejects GROUP BY reason"))
    return dict(points=[dict(zip(("rig","ts","kpa","rpm","flow","flag"), r))
                        for r in reversed(rows)], rejects=reasons, limit=LIMIT,
                now=int(time.time()))


def sample(rig, ts):
    rand = random.Random(ts + (rig == "R02"))
    bar = rig == "R02"
    pressure = 14300 + 1300*math.sin(ts/7) + rand.uniform(-350,350)
    if (ts + 25*bar) % 60 < 8:
        pressure += 5500
    return dict(rig=rig, ts=ts, pressure=pressure/(100 if bar else 1),
                unit="bar" if bar else "kPa", rpm=rand.randrange(111,126),
                flow=round(32+3*math.cos(ts/5)+rand.random(), 1))


def simulate(path):
    with closing(sqlite3.connect(path)) as db:
        now = int(time.time())
        ingest(db, [sample(r,t) for t in range(now-119,now) for r in RIGS])
        while True:
            tick = int(time.time())
            ingest(db, [sample(r,tick) for r in RIGS])
            time.sleep(max(.01, tick+1-time.time()))


class Handler(BaseHTTPRequestHandler):
    def reply(self, data, status=200):
        html = isinstance(data, bytes)
        body = data if html else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if html else "application/json")
                         + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            return self.reply(Path(__file__).with_name("index.html").read_bytes())
        rig = self.path.split("/")[-1]
        if rig in RIGS and self.path == "/api/" + rig:
            with closing(sqlite3.connect(self.server.path)) as db:
                return self.reply(snapshot(db, rig))
        self.reply({"error":"unknown route"}, 404)

    def do_POST(self):
        if self.path != "/api/events":
            return self.reply({"error":"unknown route"}, 404)
        if self.headers.get_content_type() != "application/json":
            return self.reply({"error":"expected JSON"}, 415)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 262144:
                raise ValueError
            rows = json.loads(self.rfile.read(size))
            if not isinstance(rows, list) or not 1 <= len(rows) <= 500:
                raise ValueError
        except (ValueError, RecursionError):
            return self.reply({"error":"expected 1-500 events, max 256 KiB"}, 400)
        with closing(sqlite3.connect(self.server.path)) as db:
            self.reply(ingest(db, rows))


def create(path, port=0):
    with closing(sqlite3.connect(path)) as db:
        db.executescript(SCHEMA)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.path = path
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--db", default="rig.db")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    with create(args.db, args.port) as app:
        if args.demo:
            Thread(target=simulate, args=(args.db,), daemon=True).start()
        print(f"http://127.0.0.1:{app.server_port}", flush=True)
        app.serve_forever()
