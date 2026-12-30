"""The health report: healthy, late, stopped, restarted and broken data."""

import json
import tempfile
from datetime import datetime
from pathlib import Path
from unittest import mock

from monitor import db, health
from tests.support import NOW, DBTestCase

STARTED = NOW - 7 * 86400   # the server has been up for a week


class Health(DBTestCase):
    def setUp(self):
        super().setUp()
        self._data = tempfile.TemporaryDirectory()
        self.addCleanup(self._data.cleanup)
        patcher = mock.patch.object(health, "DATA", Path(self._data.name))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.write_healthy()

    # ------------------------------------------------------------ fixtures

    def write(self, name, obj):
        (Path(self._data.name) / f"{name}.json").write_text(json.dumps(obj))

    def write_healthy(self, at=NOW - 60):
        """Every file as a working poller leaves it, a minute ago."""
        gauges = [{"id": f"g{i}", "kind": "level", "ts": at - 900, "state": "normal"} for i in range(20)]
        self.write("live", {"generated": at, "stations": gauges})
        self.write("overflows", {"generated": at, "overflows":
                                 [{"id": f"o{i}", "state": "spilling" if i < 3 else "quiet"} for i in range(390)]})
        self.write("warnings", {"generated": at, "warnings": [{"severity": 2}, {"severity": 3}, {"severity": 3}]})
        self.write("weather", {"generated": at, "warnings": [{"level": "Yellow"}]})
        self.write("powercuts", {"generated": at, "updated": at - 300, "power_cuts": [{"off": 12}, {"off": 3}]})
        self.write("drought", {"generated": at - 3 * 3600, "stages": [{"stage": "Drought", "text": "Cornwall"}],
                               "report": {"period": "19 to 25 October 2026",
                                          "published": datetime.fromtimestamp(NOW - 5 * 86400).astimezone().isoformat()}})
        self.write("bathing", {"generated": at, "bathing_waters": [{"id": "1"}, {"id": "2"}]})
        self.write("marine", {"generated": at, "stations": [
            {"id": "62107", "source": "ndbc", "ts": at - 1800, "state": "live"},
            {"id": "cco-looe", "source": "cco", "ts": at - 1800, "state": "live"},
            {"id": "cco-bude", "source": "cco", "ts": at - 1800, "state": "live"},
        ]})
        db.set_meta(self.con, "bathing_refreshed", at - 1200)
        self.con.execute("DELETE FROM tide_events")
        self.con.execute("INSERT INTO tide_events (station, ts, kind, height) VALUES ('cco-pi', ?, 'high', 3.1)",
                         (NOW + 40 * 3600,))
        self.con.commit()

    def build(self, now=NOW, started=STARTED):
        return health.build(now=now, started=started)

    def checks(self, report):
        return {c["name"]: c for c in report["checks"]}

    # ------------------------------------------------------------ healthy

    def test_healthy(self):
        r = self.build()
        self.assertEqual(r["app"], "Monitoring Cornwall")
        self.assertEqual(r["status"], "ok", [c for c in r["checks"] if c["status"] != "ok"])
        for c in r["checks"]:
            self.assertNotIn("why", c)
            self.assertIn("warn_when", c)
            self.assertTrue("last_good" in c or "value" in c, c)

    def test_times_are_iso_with_an_offset(self):
        r = self.build()
        for t in [r["time"]] + [c["last_good"] for c in r["checks"] if "last_good" in c]:
            self.assertIsNotNone(datetime.fromisoformat(t).utcoffset(), t)
        # Summer time is shown as such.
        self.assertTrue(health.iso(1_783_000_000).endswith("+01:00"))

    def test_last_good_is_when_the_data_arrived(self):
        c = self.checks(self.build())
        self.assertEqual(c["River and rain gauges"]["last_good"], health.iso(NOW - 960))
        self.assertEqual(c["Bathing waters"]["last_good"], health.iso(NOW - 1260))

    def test_numbers_come_first_in_importance(self):
        n = self.build()["numbers"]
        self.assertEqual([x["name"] for x in n[:3]],
                         ["Flood warnings and alerts in force", "Storm overflows spilling now", "Customers without power"])
        self.assertEqual([x["text"] for x in n[:3]], ["1 warning, 2 alerts", "3 spilling", "15 customers"])
        self.assertFalse(any(x["stale"] for x in n))
        by = {x["name"]: x["text"] for x in n}
        self.assertEqual(by["Gauges reporting"], "20 of 20")
        self.assertEqual(by["Met Office weather warnings"], "1 yellow")
        self.assertEqual(by["Drought status"], "Drought")

    # ------------------------------------------------------------ late and stopped

    def test_poller_late_then_stopped(self):
        self.write_healthy(at=NOW - 20 * 60)
        r = self.build()
        self.assertEqual(self.checks(r)["Poller"]["status"], "warn")
        self.assertEqual(r["status"], "warn")
        self.write_healthy(at=NOW - 40 * 60)
        r = self.build()
        poller = self.checks(r)["Poller"]
        self.assertEqual(poller["status"], "bad")
        self.assertIn("40 minutes", poller["why"])
        self.assertEqual(r["status"], "bad")
        self.assertTrue(all(x["stale"] for x in r["numbers"][:3]))

    def test_a_late_source_is_warn_at_most(self):
        live = json.loads((health.DATA / "live.json").read_text())
        for s in live["stations"]:
            s["ts"] = NOW - 2 * 86400
        self.write("live", live)
        r = self.build()
        c = self.checks(r)
        self.assertEqual(c["River and rain gauges"]["status"], "warn")
        self.assertIn("2 days", c["River and rain gauges"]["why"])
        self.assertEqual(c["Poller"]["status"], "ok")
        self.assertEqual(r["status"], "warn")
        self.assertTrue({x["name"]: x for x in r["numbers"]}["Gauges reporting"]["stale"])

    def test_a_feed_that_stopped_answering(self):
        # The other files are rewritten; the overflows file is left as it was.
        self.write("overflows", {"generated": NOW - 3600, "overflows": [{"state": "quiet"}] * 390})
        c = self.checks(self.build())
        self.assertEqual(c["Storm overflows"]["status"], "warn")
        self.assertEqual(c["Poller"]["status"], "ok")

    def test_too_few_overflows_listed(self):
        self.write("overflows", {"generated": NOW - 60, "overflows": [{"state": "quiet"}] * 12})
        c = self.checks(self.build())["Storm overflows"]
        self.assertEqual(c["status"], "warn")
        self.assertIn("12", c["why"])

    def test_most_gauges_out_of_date(self):
        live = json.loads((health.DATA / "live.json").read_text())
        for s in live["stations"][:10]:
            s["ts"] = NOW - 86400
        self.write("live", live)
        c = self.checks(self.build())["River and rain gauges"]
        self.assertEqual(c["status"], "warn")
        self.assertIn("10 of 20", c["why"])

    def test_a_few_gauges_out_is_a_note_not_a_fault(self):
        live = json.loads((health.DATA / "live.json").read_text())
        live["stations"][0]["ts"] = NOW - 10 * 86400
        self.write("live", live)
        r = self.build()
        self.assertEqual(self.checks(r)["River and rain gauges"]["status"], "ok")
        self.assertTrue(any(n.startswith("1 gauge has sent nothing") for n in r["notes"]))

    def test_national_grid_not_updating_its_file(self):
        self.write("powercuts", {"generated": NOW - 60, "updated": NOW - 3 * 3600, "power_cuts": []})
        c = self.checks(self.build())["Power cuts"]
        self.assertEqual(c["status"], "warn")
        self.assertIn("National Grid", c["why"])

    def test_drought_is_due_every_six_hours(self):
        drought = json.loads((health.DATA / "drought.json").read_text())
        drought["generated"] = NOW - 6 * 3600
        self.write("drought", drought)
        self.assertEqual(self.checks(self.build())["Drought report"]["status"], "ok")
        drought["generated"] = NOW - 14 * 3600
        self.write("drought", drought)
        self.assertEqual(self.checks(self.build())["Drought report"]["status"], "warn")

    def test_drought_report_late(self):
        drought = json.loads((health.DATA / "drought.json").read_text())
        drought["report"]["published"] = datetime.fromtimestamp(NOW - 12 * 86400).astimezone().isoformat()
        self.write("drought", drought)
        c = self.checks(self.build())["Drought report"]
        self.assertEqual(c["status"], "warn")
        self.assertIn("19 to 25 October 2026", c["why"])

    def test_bathing_refresh_failing(self):
        # bathing.json is rewritten every cycle, so only the stored read time shows a failing feed.
        db.set_meta(self.con, "bathing_refreshed", NOW - 5 * 3600)
        self.con.commit()
        self.assertEqual(self.checks(self.build())["Bathing waters"]["status"], "warn")

    def test_sea_stations_failing_behind_a_fresh_file(self):
        marine = json.loads((health.DATA / "marine.json").read_text())
        for s in marine["stations"]:
            if s["source"] == "cco":
                s["ts"] = NOW - 5 * 3600
        self.write("marine", marine)
        c = self.checks(self.build())
        self.assertEqual(c["Wave buoys and coastal weather stations"]["status"], "warn")
        self.assertEqual(c["Offshore stations"]["status"], "ok")

    def test_one_buoy_in_for_maintenance_is_a_note(self):
        marine = json.loads((health.DATA / "marine.json").read_text())
        marine["stations"][1].update(ts=NOW - 9 * 86400, state="stale")
        self.write("marine", marine)
        r = self.build()
        self.assertEqual(self.checks(r)["Wave buoys and coastal weather stations"]["status"], "ok")
        self.assertTrue(any("1 of 2 wave buoys" in n for n in r["notes"]))

    def test_tide_predictions_running_out(self):
        self.con.execute("UPDATE tide_events SET ts = ?", (NOW + 3 * 3600,))
        self.con.commit()
        c = self.checks(self.build())["Tide predictions"]
        self.assertEqual((c["status"], c["value"]), ("warn", "3 hours ahead"))
        self.con.execute("UPDATE tide_events SET ts = ?", (NOW - 3600,))
        self.con.commit()
        self.assertEqual(self.checks(self.build())["Tide predictions"]["value"], "none ahead")

    # ------------------------------------------------------------ restarts

    def test_not_faulted_before_it_is_due(self):
        # Everything was read 25 minutes ago, and the server restarted 12
        # minutes ago, when nothing was overdue; its first cycle is still running.
        self.write_healthy(at=NOW - 25 * 60)
        r = self.build(started=NOW - 12 * 60)
        c = self.checks(r)
        self.assertEqual(c["Poller"]["status"], "unknown")
        self.assertEqual(c["Storm overflows"]["status"], "unknown")
        self.assertEqual(r["status"], "warn")   # unknown counts as warn
        # Once due, the fault shows.
        r = self.build(started=NOW - 16 * 60)
        self.assertEqual(self.checks(r)["Poller"]["status"], "warn")

    def test_a_restart_doesnt_hide_a_fault(self):
        # The poller stopped 40 minutes ago, and the server keeps restarting.
        self.write_healthy(at=NOW - 40 * 60)
        r = self.build(started=NOW - 60)
        self.assertEqual(self.checks(r)["Poller"]["status"], "bad")
        self.assertEqual(r["status"], "bad")

    def test_after_a_long_outage_the_data_is_old_until_read(self):
        self.write_healthy(at=NOW - 2 * 86400)
        r = self.build(started=NOW - 180)
        self.assertEqual(self.checks(r)["Poller"]["status"], "bad")

    def test_nothing_read_yet_on_a_first_run(self):
        for f in health.DATA.iterdir():
            f.unlink()
        r = self.build(started=NOW - 60)
        self.assertEqual(self.checks(r)["Poller"]["status"], "unknown")

    def test_a_feed_read_since_the_restart_is_judged_normally(self):
        self.write_healthy(at=NOW - 60)
        self.assertEqual(self.build(started=NOW - 180)["status"], "ok")

    # ------------------------------------------------------------ missing and broken

    def test_no_data_at_all(self):
        for f in health.DATA.iterdir():
            f.unlink()
        with mock.patch.object(db, "DB_PATH", Path(self._data.name) / "missing.db"):
            r = self.build()
        self.assertEqual(r["status"], "bad")
        self.assertEqual(self.checks(r)["Poller"]["status"], "bad")
        self.assertEqual(r["numbers"], [])
        self.assertNotEqual(self.checks(r)["Tide predictions"]["status"], "ok")

    def test_a_corrupt_file_is_not_ok(self):
        (health.DATA / "overflows.json").write_text("{not json")
        r = self.build()
        self.assertNotEqual(self.checks(r)["Storm overflows"]["status"], "ok")
        self.assertEqual(len(r["checks"]), 11)

    def test_a_broken_check_says_so_without_the_error(self):
        with mock.patch.object(health, "drought_check", side_effect=RuntimeError("/srv/secret/path exploded")):
            r = self.build()
        c = self.checks(r)["Drought report"]
        self.assertEqual(c["status"], "unknown")
        self.assertNotIn("secret", json.dumps(r))
        self.assertEqual(r["status"], "warn")

    def test_nothing_private_in_the_answer(self):
        self.write_healthy(at=NOW - 40 * 60)
        text = json.dumps(self.build())
        for leak in (str(health.ROOT), str(health.DATA), "monitor.db", "Traceback", "key", "/srv", "/Users"):
            self.assertNotIn(leak, text)

    def test_overall_status(self):
        self.assertEqual(health.overall([]), "unknown")
        self.assertEqual(health.overall([{"status": "ok"}, {"status": "unknown"}]), "warn")
        self.assertEqual(health.overall([{"status": "warn"}, {"status": "bad"}, {"status": "unknown"}]), "bad")
        self.assertEqual(health.overall([{"status": "ok"}]), "ok")
