# Copyright (C) 2026 Safari — GPL-3.0-or-later
"""Fake systemd and compositor tests for explicit wallpaper scheduling lifecycle."""
from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from iarch.cli import wallpaper_scheduler as scheduler

class SchedulerTests(unittest.TestCase):
    def test_enable_writes_user_scoped_units_and_timer_and_apply_dispatches(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); schedule=root/"schedule.json"; schedule.write_text('{"version":1}')
            state=root/"state.json"; unit=root/"service"; timer=root/"timer"
            with mock.patch.object(scheduler, "STATE", state), mock.patch.object(scheduler, "UNIT", unit), \
                 mock.patch.object(scheduler, "TIMER", timer), \
                 mock.patch.object(scheduler.wallpaper_library, "schedule_file", return_value=schedule), \
                 mock.patch.object(scheduler.wallpaper_library, "scheduled_image", return_value="img"), \
                 mock.patch.object(scheduler.subprocess, "run") as run:
                result=scheduler.enable("day")
            self.assertIn("disable", result)
            self.assertIn("OnUnitActiveSec=60s", timer.read_text())
            self.assertIn("Type=oneshot", unit.read_text())
            self.assertEqual({"version":1,"mode":"schedule","schedule":"day"}, json.loads(state.read_text()))
            self.assertEqual(2, run.call_count)

    def test_disable_removes_only_own_state_and_units_without_touching_daemon(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); state=root/"state"; state.write_text('{}')
            unit=root/"service"; unit.write_text("iarch.cli.wallpaper_scheduler apply"); timer=root/"timer"; timer.write_text("Description=Check the iarch wallpaper schedule")
            with mock.patch.object(scheduler,"STATE",state), mock.patch.object(scheduler,"UNIT",unit), \
                 mock.patch.object(scheduler,"TIMER",timer), mock.patch.object(scheduler.subprocess,"run") as run:
                self.assertIn("no wallpaper daemon", scheduler.disable())
            self.assertFalse(state.exists()); self.assertFalse(unit.exists()); self.assertFalse(timer.exists())
            self.assertTrue(all("awww" not in str(call) for call in run.call_args_list))

    def test_slideshow_advances_only_when_interval_elapsed(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); config=root/".config/iarch"; (config/"wallpaper-slideshows").mkdir(parents=True)
            (config/"wallpaper-slideshows/day.json").write_text(json.dumps({"version":1,"images":["a","b"],"interval_seconds":60}))
            state=root/"state.json"; state.write_text(json.dumps({"version":1,"mode":"slideshow","name":"day","index":-1,"last_applied":0}))
            with mock.patch.object(scheduler,"STATE",state), mock.patch.object(scheduler.Path,"home",return_value=root), \
                 mock.patch.object(scheduler.livewall,"apply",return_value="applied") as apply:
                self.assertEqual("applied",scheduler.apply_current(now=100))
                self.assertIn("not elapsed",scheduler.apply_current(now=120))
                self.assertEqual("applied",scheduler.apply_current(now=160))
            self.assertEqual(["a","b"],[call.args[0] for call in apply.call_args_list])

    def test_missing_ownership_marker_does_not_disable_anything(self):
        with tempfile.TemporaryDirectory() as temp:
            state=Path(temp)/"absent"
            with mock.patch.object(scheduler,"STATE",state), mock.patch.object(scheduler.subprocess,"run") as run:
                self.assertIn("No iarch", scheduler.disable())
            run.assert_not_called()

if __name__ == "__main__": unittest.main()
