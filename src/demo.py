import csv
import json
import sqlite3
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Iterable, Protocol

from .metrics import STEP, Alarm, measure, summarize

DATA = Path(__file__).resolve().parents[1] / "data"


class Adapter(Protocol):
    def snapshots(self) -> Iterable[dict]: ...


class Sample:
    def snapshots(self):
        return json.loads((DATA / "market.json").read_text(encoding="utf8"))


def replay(db, adapter: Adapter):
    db.execute("""CREATE TABLE IF NOT EXISTS history(
        platform TEXT, at TEXT, metrics TEXT, PRIMARY KEY(platform, at))""")
    alarms = defaultdict(Alarm)
    previous = {}
    with db:
        for row in adapter.snapshots():
            p, states = row["platform"], row["states"]
            at = datetime.fromisoformat(row["at"])
            alarm = alarms[p]
            prior = previous.get(p) if alarm.last and at - alarm.last == STEP else None
            result = measure(states, prior)
            result["event"] = alarm.observe(at, result["rate"])
            previous[p] = states
            db.execute("INSERT OR REPLACE INTO history VALUES(?,?,?)",
                       (p, row["at"], json.dumps(result)))


def read_csv(name):
    with (DATA / name).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def demo():
    db = sqlite3.connect(":memory:")
    try:
        replay(db, Sample())
        market = [dict(platform=p, at=t, **json.loads(raw))
                  for p, t, raw in db.execute("SELECT * FROM history ORDER BY at, platform")]
    finally:
        db.close()
    return market, summarize(read_csv("work.csv"), read_csv("sales.csv"))
