import json
import sqlite3
import tempfile
import unittest
from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from server import SCHEMA, create, ingest, normalize, sample, snapshot


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(SCHEMA)
        self.a = dict(sample("R01", 1000), pressure=180, unit="bar")

    def test_units_and_boundary(self):
        self.assertEqual(normalize(self.a)[2::3], (18000, "HIGH"))
        self.assertEqual(normalize(dict(self.a, pressure=179.99))[-1], "OK")

    def test_replay_across_units(self):
        stats = ingest(self.db, [self.a, dict(self.a, pressure=18000, unit="kPa")])
        self.assertEqual(stats, dict(saved=1, replayed=1, rejected=0))

    def test_conflict_preserves_original(self):
        ingest(self.db, [self.a, dict(self.a, rpm=0)])
        view = snapshot(self.db, "R01")
        self.assertEqual(view["points"][0]["rpm"], self.a["rpm"])
        self.assertEqual(view["rejects"], {"conflicting replay":1})

    def test_partial_batch(self):
        bad = [None, {}, dict(self.a, flow=-1), dict(self.a, unit="psi"),
               dict(self.a, ts=True), dict(self.a, rpm=float("nan"))]
        self.assertEqual(ingest(self.db, bad+[self.a])["rejected"], len(bad))
        self.assertEqual(len(snapshot(self.db,"R01")["points"]), 1)

    def test_isolation(self):
        self.assertEqual(ingest(self.db,[self.a,dict(self.a,rig="R02")])["saved"],2)
        self.assertEqual(len(snapshot(self.db,"R02")["points"]),1)

    def test_late_and_window(self):
        ingest(self.db,[dict(self.a,ts=t) for t in range(130,0,-1)])
        self.assertEqual([p["ts"] for p in snapshot(self.db,"R01")["points"]],
                         list(range(11,131)))

    def test_http_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp, create(tmp+"/test.db") as app:
            thread = Thread(target=app.serve_forever,daemon=True)
            thread.start()
            url = f"http://127.0.0.1:{app.server_port}/api/"
            try:
                def post(data):
                    req = Request(url+"events",json.dumps(data).encode(),
                                  {"Content-Type":"application/json"})
                    with urlopen(req,timeout=3) as response:
                        return json.load(response)
                self.assertEqual(post([self.a,self.a,{}]),
                                 dict(saved=1,replayed=1,rejected=1))
                with urlopen(url+"R01",timeout=3) as response:
                    self.assertEqual(json.load(response)["points"][0]["kpa"],18000)
                with self.assertRaises(HTTPError) as err:
                    post([])
                self.assertEqual(err.exception.code,400)
            finally:
                app.shutdown()
                thread.join()
