from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta

STEP = timedelta(minutes=5)


def ratio(n, d):
    return n / d if d else None


def measure(states, previous=None):
    connected = sum(s == "C" for s in states.values())
    waiting = sum(s == "W" for s in states.values())
    eligible = [states[k] for k, s in (previous or {}).items()
                if s == "W" and states.get(k) in ("C", "W")]
    return dict(connected=connected, waiting=waiting,
                unknown=len(states) - connected - waiting,
                rate=ratio(connected, connected + waiting),
                moved=eligible.count("C"), eligible=len(eligible),
                transition=ratio(eligible.count("C"), len(eligible)))


@dataclass
class Alarm:
    warning: float = 0.65
    low: float = 0.55
    recovery: float = 0.75
    duration: timedelta = timedelta(minutes=10)
    since: datetime | None = None
    last: datetime | None = None
    level: str | None = None

    def observe(self, at, rate):
        if self.last and at <= self.last:
            raise ValueError("timestamps must increase")
        if self.last and at - self.last > STEP:
            self.since = None
        self.last = at
        if rate is None or rate >= self.low:
            self.since = None
        else:
            self.since = self.since or at

        if rate is None:
            return None
        if rate >= self.recovery and self.level:
            self.level = None
            return "recovered"
        if self.level == "alert":
            return None
        if self.since and at - self.since >= self.duration:
            self.level = "alert"
            return "alert"
        if rate < self.warning and self.level is None:
            self.level = "warning"
            return "warning"
        return None


def summarize(work, sales):
    totals = defaultdict(lambda: [0, 0, 0])
    days = set()
    for row in work:
        day = date.fromisoformat(row["day"])
        platform = row["platform"]
        online, connected = int(row["online_min"]), int(row["connected_min"])
        if not 0 <= connected <= online:
            raise ValueError("invalid minutes")
        days.add((day, platform))
        group = totals[day.strftime("%Y-%m"), platform]
        group[0] += online
        group[1] += online - connected
    reported = set()
    for row in sales:
        day = date.fromisoformat(row["day"])
        platform = row["platform"]
        reported.add((day, platform))
        totals[day.strftime("%Y-%m"), platform][2] += int(row["amount"])
    if reported != days:
        raise ValueError("work and sales dates must match, including zero sales")
    return [dict(month=m, platform=p, online=t, waiting=w, sales=a,
                 hourly=ratio(a * 60, t))
            for (m, p), (t, w, a) in sorted(totals.items())]
