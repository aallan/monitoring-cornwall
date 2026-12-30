"""Whether the site is doing its job: the answer to GET /api/health.

Each check is judged when asked, from the data the site publishes in
site/data/ and from the database, never from a job saying it finished. The
endpoint is public, so it reports only ages, counts and states the site
already shows: no error text, file paths, versions, keys or server details.

A check is "warn" when something is late or partly wrong but the site is
still usable, and "bad" only when the site's own work has stopped. A late
outside source is "warn" at most. A check that was within its limit when the
server restarted, and has gone over it before the server could read it again,
is "unknown" until it's due; one that was already overdue stays a fault.
"""

import json
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import db

APP = "Monitoring Cornwall"
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
UK = ZoneInfo("Europe/London")

MINUTE, HOUR, DAY = 60, 3600, 86400

# The limits. Most feeds are read every 5 minutes, so 20 minutes is three
# missed reads; slower feeds get about two missed reads.
POLLER_WARN, POLLER_BAD = 15 * MINUTE, 30 * MINUTE
GAUGES_WARN = HOUR                 # the map's status line says "(delayed)" past this
GAUGES_FRESH = 3 * HOUR            # a gauge is out of date past this (live.STALE_AFTER)
GAUGES_MIN_SHARE = 0.75            # fewer up-to-date gauges than this is partly wrong
FEED_WARN = 20 * MINUTE
NGED_WARN = 2 * HOUR               # National Grid's own upload of its file
OVERFLOWS_MIN = 300                # about 390 are listed; far fewer means a feed change
DROUGHT_WARN = 13 * HOUR           # read every 6 hours
DROUGHT_REPORT_WARN = 10 * DAY     # the report is weekly, and slips at holidays
BATHING_WARN = 3 * HOUR            # read hourly
SEA_WARN = 3 * HOUR                # the stations report every 30 to 60 minutes
SEA_STALE = 6 * HOUR               # a station is out of date past this (marine.STALE_AFTER)
TIDES_WARN = 12 * HOUR             # predictions are fetched 48 hours ahead

RANK = {"ok": 0, "unknown": 1, "warn": 1, "bad": 2}


def iso(ts):
    return datetime.fromtimestamp(ts, UK).isoformat(timespec="seconds")


def clock(ts, now):
    """A time as a person would say it: 14:05, or Tue 29 Dec 14:05 if not today."""
    t, today = datetime.fromtimestamp(ts, UK), datetime.fromtimestamp(now, UK)
    return t.strftime("%H:%M") if t.date() == today.date() else t.strftime("%a %d %b %H:%M")


def ago(seconds):
    if seconds < 2 * HOUR:
        return f"{round(seconds / MINUTE)} minutes"
    if seconds < 2 * DAY:
        return f"{round(seconds / HOUR)} hours"
    return f"{round(seconds / DAY)} days"


def read(name):
    """A published data file, or None if it's missing or unreadable."""
    try:
        return json.loads((DATA / name).read_text())
    except (OSError, ValueError):
        return None


def query(sql, args=()):
    """One value from the database, read-only, or None. Never waits long."""
    try:
        con = sqlite3.connect(f"file:{db.DB_PATH}?mode=ro", uri=True, timeout=1)
        try:
            row = con.execute(sql, args).fetchone()
        finally:
            con.close()
        return row[0] if row else None
    except sqlite3.Error:
        return None


def check(name, status, last_good=None, value=None, warn_when=None, bad_when=None, why=None):
    out = {"name": name, "status": status}
    if last_good is not None:
        out["last_good"] = iso(last_good)
    if value is not None:
        out["value"] = value
    if warn_when:
        out["warn_when"] = warn_when
    if bad_when:
        out["bad_when"] = bad_when
    if status != "ok" and why:
        out["why"] = why
    return out


def by_age(name, last_good, now, started, warn, warn_when, late, missing,
           bad=None, bad_when=None):
    """A check on how old the newest good data is. `late` and `missing` are
    the reasons given when it's too old or there's none."""
    if last_good is None:
        status, why = ("bad" if bad else "warn"), missing
    else:
        age = now - last_good
        status = "bad" if bad and age > bad else "warn" if age > warn else "ok"
        why = late.format(ago=ago(age), at=clock(last_good, now))
    # Not due yet: it was within its limit when the server restarted, and the
    # server hasn't had time to read it again. One already overdue then stays
    # a fault, so a server that keeps restarting can't hide one.
    if status != "ok" and now - started < warn and (
            last_good is None or last_good < started and started - last_good <= warn):
        status, why = "unknown", "The server has just restarted and hasn't read this again yet."
    return check(name, status, last_good, warn_when=warn_when, bad_when=bad_when, why=why)


def worst(*statuses):
    return max(statuses, key=lambda s: (RANK[s], s == "warn"))


# ---------------------------------------------------------------- the checks

def poller(files, now, started):
    """The poll loop rewrites the bathing and sea summaries every cycle, from
    the database, whether or not their feeds answered; so the newest file of
    all is when the loop last went round."""
    times = [f["generated"] for f in files.values() if isinstance(f, dict) and "generated" in f]
    return by_age("Poller", max(times) if times else None, now, started, POLLER_WARN,
                  "no cycle for 15 minutes", "The poller last finished a cycle {ago} ago.",
                  "The site has no data files.", bad=POLLER_BAD, bad_when="no cycle for 30 minutes")


def gauges(live, now, started):
    stations = (live or {}).get("stations") or []
    times = [s["ts"] for s in stations if s.get("ts")]
    c = by_age("River and rain gauges", max(times) if times else None, now, started, GAUGES_WARN,
               "newest reading over 1 hour old, or under 3 in 4 up to date",
               "The Environment Agency's newest reading is {ago} old.",
               "No gauge readings have been read.")
    fresh = sum(1 for t in times if now - t <= GAUGES_FRESH)
    if c["status"] == "ok" and stations and fresh < GAUGES_MIN_SHARE * len(stations):
        c.update(status="warn", why=f"Only {fresh} of {len(stations)} gauges have reported in the last 3 hours.")
    return c


def feed(name, data, now, started, source):
    return by_age(name, (data or {}).get("generated"), now, started, FEED_WARN,
                  "not read for 20 minutes", f"{source} last answered {{ago}} ago, at {{at}}.",
                  f"{source} hasn't been read.")


def overflow_check(data, now, started):
    c = feed("Storm overflows", data, now, started, "South West Water's feed")
    n = len((data or {}).get("overflows") or [])
    c["warn_when"] = "not read for 20 minutes, or under 300 listed"
    if c["status"] == "ok" and n < OVERFLOWS_MIN:
        c.update(status="warn", why=f"Only {n} overflows are listed, where about 390 are expected.")
    return c


def powercut_check(data, now, started):
    c = feed("Power cuts", data, now, started, "National Grid's list of power cuts")
    uploaded = (data or {}).get("updated")
    c["warn_when"] = "not read for 20 minutes, or not updated by National Grid for 2 hours"
    if c["status"] == "ok" and uploaded and now - uploaded > NGED_WARN:
        c.update(status="warn", why=f"National Grid hasn't updated its list since {clock(uploaded, now)}.")
    return c


def drought_check(data, now, started):
    c = by_age("Drought report", (data or {}).get("generated"), now, started, DROUGHT_WARN,
               "not read for 13 hours, or no new weekly report for 10 days",
               "GOV.UK last answered {ago} ago.", "The drought report hasn't been read.")
    published = (data or {}).get("report", {}).get("published")
    if c["status"] == "ok" and published:
        try:
            ts = datetime.fromisoformat(published).timestamp()
        except ValueError:
            ts = None
        if ts and now - ts > DROUGHT_REPORT_WARN:
            c.update(status="warn", why=f"The Environment Agency's weekly report is late; "
                                        f"the latest covers {data['report'].get('period', 'an earlier week')}.")
    return c


def bathing_check(data, now, started):
    refreshed = query("SELECT value FROM meta WHERE key = 'bathing_refreshed'")
    c = by_age("Bathing waters", int(refreshed) if refreshed else None, now, started, BATHING_WARN,
               "not read for 3 hours, or none listed",
               "The Environment Agency's bathing water data last answered {ago} ago.",
               "The bathing water data hasn't been read.")
    if c["status"] == "ok" and not (data or {}).get("bathing_waters"):
        c.update(status="warn", why="No bathing waters are listed.")
    return c


def sea_check(name, stations, now, started, source):
    times = [s["ts"] for s in stations if s.get("ts")]
    return by_age(name, max(times) if times else None, now, started, SEA_WARN,
                  "newest reading over 3 hours old",
                  f"The newest reading from {source} is {{ago}} old.",
                  f"Nothing has been read from {source}.")


def tides_check(now):
    ahead = query("SELECT MAX(ts) FROM tide_events")
    if ahead is None:
        return check("Tide predictions", "warn", warn_when="under 12 hours of predictions ahead",
                     why="No tide predictions are held.")
    hours = round((ahead - now) / HOUR)
    status = "warn" if ahead - now < TIDES_WARN else "ok"
    return check("Tide predictions", status, value=f"{hours} hours ahead" if hours > 0 else "none ahead",
                 warn_when="under 12 hours of predictions ahead",
                 why="The predictions for Port Isaac are running out.")


# ---------------------------------------------------------------- the answer

def build(now=None, started=0):
    now = int(now or time.time())
    names = ("live", "overflows", "warnings", "weather", "powercuts", "drought", "bathing", "marine")
    files = {n: read(f"{n}.json") for n in names}
    marine = (files["marine"] or {}).get("stations") or []
    coastal = [s for s in marine if s.get("source") == "cco"]
    offshore = [s for s in marine if s.get("source") != "cco"]

    steps = [
        ("Poller", lambda: poller(files, now, started)),
        ("River and rain gauges", lambda: gauges(files["live"], now, started)),
        ("Storm overflows", lambda: overflow_check(files["overflows"], now, started)),
        ("Flood warnings", lambda: feed("Flood warnings", files["warnings"], now, started,
                                        "The Environment Agency's flood warnings")),
        ("Weather warnings", lambda: feed("Weather warnings", files["weather"], now, started,
                                          "The Met Office's warnings")),
        ("Power cuts", lambda: powercut_check(files["powercuts"], now, started)),
        ("Drought report", lambda: drought_check(files["drought"], now, started)),
        ("Bathing waters", lambda: bathing_check(files["bathing"], now, started)),
        ("Offshore stations", lambda: sea_check("Offshore stations", offshore, now, started,
                                                "the Met Office's offshore stations")),
        ("Wave buoys and coastal weather stations",
         lambda: sea_check("Wave buoys and coastal weather stations", coastal, now, started,
                           "the Channel Coastal Observatory")),
        ("Tide predictions", lambda: tides_check(now)),
    ]
    checks = []
    for name, step in steps:
        try:
            checks.append(step())
        except Exception:  # noqa: BLE001 - one broken check doesn't hide the others
            checks.append({"name": name, "status": "unknown", "why": "This couldn't be checked."})
    by_name = {c["name"]: c for c in checks}

    def fresh(name):
        return by_name.get(name, {}).get("status") == "ok"

    return {
        "app": APP,
        "time": iso(now),
        "status": overall(checks),
        "checks": checks,
        "numbers": numbers(files, fresh, now),
        "notes": notes(files, coastal, now),
    }


def overall(checks):
    if not checks:
        return "unknown"
    s = worst(*(c["status"] for c in checks))
    return "warn" if s == "unknown" else s


def plural(n, word, words=None):
    return f"{n} {word if n == 1 else words or word + 's'}"


def numbers(files, fresh, now):
    out = []
    w = files["warnings"]
    if w is not None:
        warns = [x for x in w.get("warnings", []) if x.get("severity") in (1, 2)]
        alerts = [x for x in w.get("warnings", []) if x.get("severity") == 3]
        text = ", ".join(p for p in (plural(len(warns), "warning") if warns else "",
                                     plural(len(alerts), "alert") if alerts else "") if p) or "None"
        out.append({"text": text, "name": "Flood warnings and alerts in force", "stale": not fresh("Flood warnings")})
    o = files["overflows"]
    if o is not None:
        spilling = sum(1 for x in o.get("overflows", []) if x.get("state") == "spilling")
        out.append({"text": f"{spilling} spilling", "name": "Storm overflows spilling now",
                    "stale": not fresh("Storm overflows")})
    p = files["powercuts"]
    if p is not None:
        off = sum(c.get("off", 0) for c in p.get("power_cuts", []))
        out.append({"text": plural(off, "customer"), "name": "Customers without power",
                    "stale": not fresh("Power cuts")})
    live = files["live"]
    if live is not None:
        st = live.get("stations", [])
        up = sum(1 for s in st if s.get("ts") and now - s["ts"] <= GAUGES_FRESH)
        out.append({"text": f"{up} of {len(st)}", "name": "Gauges reporting",
                    "stale": not fresh("River and rain gauges")})
    weather = files["weather"]
    if weather is not None:
        levels = [x.get("level", "") for x in weather.get("warnings", [])]
        text = ", ".join(f"{levels.count(lv)} {lv.lower()}" for lv in ("Red", "Amber", "Yellow") if lv in levels)
        out.append({"text": text or "None", "name": "Met Office weather warnings",
                    "stale": not fresh("Weather warnings")})
    d = files["drought"]
    if d is not None:
        stages = d.get("stages") or []
        out.append({"text": stages[0]["stage"] if stages else "None", "name": "Drought status",
                    "stale": not fresh("Drought report")})
    return out


def notes(files, coastal, now):
    out = []
    stations = (files["live"] or {}).get("stations") or []
    stale = sum(1 for s in stations if not s.get("ts") or now - s["ts"] > GAUGES_FRESH)
    # A few gauges out for repair is normal; most of them out is a fault, and the gauges check says so.
    if 0 < stale <= (1 - GAUGES_MIN_SHARE) * len(stations):
        out.append(f"{plural(stale, 'gauge has', 'gauges have')} sent nothing for over 3 hours. "
                   "The Environment Agency takes gauges offline for repair, sometimes for weeks.")
    unknown = sum(1 for s in stations if s.get("state") == "unknown")
    if unknown:
        out.append(f"{plural(unknown, 'river gauge has', 'river gauges have')} no typical range from the "
                   "Environment Agency, so the map can't say whether the level is high or low.")
    off = [s for s in coastal if s.get("state") != "live"]
    if off and len(off) < len(coastal):
        out.append(f"{len(off)} of {len(coastal)} wave buoys and coastal weather stations have sent nothing "
                   "for over 6 hours; buoys are taken in for maintenance.")
    offline = sum(1 for x in (files["overflows"] or {}).get("overflows", []) if x.get("state") == "offline")
    if offline:
        out.append(f"South West Water reports {plural(offline, 'overflow monitor')} offline.")
    if datetime.fromtimestamp(now, UK).month not in range(5, 10):
        out.append("Bathing water samples are taken from May to September, so out of season "
                   "the latest are months old and there are no pollution risk forecasts.")
    out.append("The drought report is weekly and read every 6 hours, so it's normally hours old.")
    out.append("No flood warnings, weather warnings or power cuts is the usual state.")
    return out
