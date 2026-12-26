import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal as D

from bt_config import InputError
from bt_engine import Fill, Ledger, simulate
from support import config, window


class TestEngine(unittest.TestCase):
    def test_ledger(self):
        c = config()
        w = window(c)
        a = simulate(c, w, "strategy")
        self.assertEqual(a.fills, (
            Fill(date(2026,1,7), date(2026,1,8), "BUY", D(49), D("20.2"), D("9.898")),
            Fill(date(2026,1,8), date(2026,1,9), "SELL", D(49), D("14.85"), D("7.2765"))))
        self.assertEqual(a.equity, (D("490.302"), D("720.6755"), D("720.6755")))
        b = simulate(c, w, "benchmark")
        self.assertEqual((a.open_qty, b.open_qty, b.fills[0].signal_date), (0, 49, None))
        self.assertEqual(b.equity, (D("490.302"), D("392.302"), D("980.302")))

    def test_size_and_no_trade(self):
        c = config(qty_step="10")
        w = window(c)
        self.assertEqual(simulate(c, w, "strategy").fills[0].qty, D(40))
        with self.assertRaises(InputError) as err:
            simulate(config(qty_step="100"), w, "strategy")
        self.assertEqual(err.exception.code, "INSUFFICIENT_CASH")
        flat = tuple(replace(b, open=D(10), high=D(10), low=D(10), close=D(10))
                     for b in w.warmup + w.days)
        quiet = replace(w, warmup=flat[:3], days=flat[3:])
        self.assertEqual(simulate(c, quiet, "strategy"), Ledger((), (D(1000),)*3, D(0)))
        held = simulate(c, quiet, "benchmark")
        self.assertEqual((len(held.fills), held.open_qty), (1, D(90)))

    def test_fractional_spot(self):
        c = config(venue="BITKUB", symbol="BTC_THB", asset_type="crypto_spot",
                   price_basis="raw", currency="THB", timezone="Asia/Bangkok",
                   initial_cash="25", qty_step="0.01", fee_bps="0", slippage_bps="0",
                   end="2026-01-08")
        a = simulate(c, window(c), "strategy")
        self.assertEqual((a.open_qty, a.equity, len(a.fills)), (D("1.25"), (D("12.5"),), 1))

    def test_floor_below_two_steps(self):
        c = config(initial_cash="39.9999999999999999999999999999999999",
                   fee_bps="0", slippage_bps="0")
        self.assertEqual(simulate(c, window(c), "benchmark").open_qty, D(1))

    def test_large_balance_buys_every_affordable_step(self):
        cash = 10**35 + 80
        c = config(initial_cash=str(cash), fee_bps="0", slippage_bps="0")
        w = window(c)
        first = replace(w.days[0], open=D(1), low=D(1), close=D(1))
        ledger = simulate(c, replace(w, days=(first,)), "benchmark")
        self.assertEqual(ledger.open_qty, D(cash))
        self.assertEqual(ledger.equity, (D("1.000000000000000000000000000000001E+35"),))

    def test_reentry(self):
        c = config()
        w = window(c)
        days = w.days + tuple(replace(w.days[1], date=date(2026, 1, day), close=D(close))
                              for day, close in [(13, 8), (14, 8), (15, 14), (16, 14)])
        ledger = simulate(c, replace(w, days=days), "strategy")
        self.assertEqual([fill.side for fill in ledger.fills],
                         ["BUY", "SELL", "BUY", "SELL", "BUY"])
        self.assertEqual(ledger.open_qty, ledger.fills[-1].qty)
