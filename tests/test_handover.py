"""Hand-over logic: runs never time out before or during the trading day. Run: python -m unittest discover -s tests"""
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import run_live  # noqa: E402


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


class FakeRunner:
    def __init__(self, clock):
        self.clock, self.cycles, self.saves = clock, [], []

    def save(self, market, note=""):
        self.saves.append((self.clock().strftime("%H:%M"), market, note))

    def wait(self, seconds):
        self.clock.t += timedelta(seconds=seconds)

    def cycle(self):
        self.cycles.append(self.clock().strftime("%H:%M"))
        return "OPEN"

    def daily_summary(self):
        pass


def simulate(start_hhmm):
    clock = Clock(datetime(2026, 12, 2, *map(int, start_hhmm.split(":"))))   # a Wednesday
    fake = FakeRunner(clock)
    dispatched = []
    with mock.patch.object(run_live, "now_ist", clock), \
         mock.patch.object(run_live, "Runner", lambda *a, **k: fake), \
         mock.patch.object(run_live, "dispatch_next", lambda wf: dispatched.append((clock().strftime("%H:%M"), wf)) or True), \
         mock.patch.object(sys, "argv", ["run_live.py", "--no-git", "--data-dir", "/tmp/x"]):
        run_live.main()
    return fake, dispatched, clock().strftime("%H:%M")


class HandoverTest(unittest.TestCase):
    def test_middle_of_the_night_start_hands_over_before_time_limit(self):
        fake, dispatched, ended = simulate("01:03")
        self.assertEqual(fake.cycles, [])                      # nothing to trade yet
        self.assertEqual(dispatched, [("06:43", "signals.yml")])
        self.assertLessEqual(ended, "06:44")                   # well inside GitHub's 6 h cap

    def test_early_morning_start_trades_then_hands_over_mid_day(self):
        fake, dispatched, ended = simulate("07:45")
        self.assertEqual(fake.cycles[0], "09:20")
        self.assertEqual(len(dispatched), 1)
        self.assertLessEqual(dispatched[0][0], "13:25")         # 07:45 + 5h40
        self.assertGreaterEqual(dispatched[0][0], "13:15")

    def test_late_morning_start_runs_to_the_close_without_handover(self):
        fake, dispatched, ended = simulate("11:00")
        self.assertEqual(dispatched, [])
        self.assertEqual(fake.cycles[-1][:4], "15:2")

    def test_after_close_start_does_nothing(self):
        fake, dispatched, ended = simulate("16:20")
        self.assertEqual((fake.cycles, dispatched), ([], []))


if __name__ == "__main__":
    unittest.main()
