import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal as D

from bt_signal import targets
from support import config, window


class TestSignal(unittest.TestCase):
    def test_signal_is_known_before_open(self):
        c = config()
        w = window(c)
        self.assertEqual(targets(c, w), (True, False, False))
        changed = replace(w.days[0], close=D("20"))
        alt = replace(w, days=(changed, *w.days[1:]))
        self.assertEqual(targets(c, alt)[:2], (True, True))
        shorter = window(config(end="2026-01-09"))
        self.assertEqual(targets(replace(c, end=date(2026, 1, 9)), shorter),
                         targets(c, w)[:2])
        self.assertEqual(len(targets(c, w)), len(w.days))

    def test_large_expired_close_does_not_affect_next_signal(self):
        c = config()
        w = window(c)
        first = replace(w.warmup[0], close=D("1e40"))
        alt = replace(w, warmup=(first, *w.warmup[1:]))
        self.assertEqual(targets(c, alt), (False, False, False))
