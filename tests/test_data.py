import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal

from bt_config import InputError
from bt_data import read_bars
from support import BARS, config, window


class TestData(unittest.TestCase):
    def test_date_policy(self):
        w = window(config(venue="SET", currency="THB", timezone="Asia/Bangkok"))
        self.assertEqual((len(w.warmup), len(w.days)), (3, 3))
        self.assertEqual(w.warnings, ("SESSION_CALENDAR_UNVERIFIED", "SYMBOL_DECLARED_ONLY"))
        coin = config(asset_type="crypto_spot", price_basis="raw", venue="BITKUB",
                      symbol="BTC_THB", currency="THB", timezone="Asia/Bangkok")
        with self.assertRaises(InputError) as err:
            window(coin)
        self.assertEqual(err.exception.code, "GAP")
        daily = BARS.replace(b"01-12", b"01-10")
        self.assertEqual(read_bars(daily, replace(coin, end=date(2026, 1, 10))).warnings,
                         ("SYMBOL_DECLARED_ONLY",))

    def test_crypto_gap_in_warmup(self):
        coin = config(asset_type="crypto_spot", price_basis="raw", end="2026-01-09")
        bars = BARS.replace(b"01-05", b"01-04")
        with self.assertRaises(InputError) as err:
            read_bars(bars, coin)
        self.assertEqual(err.exception.code, "GAP")
        self.assertIn("row 3", err.exception.detail)

    def test_bad_bars(self):
        mixed = b"\n".join(row + suffix for row, suffix in zip(
            BARS.splitlines(), [b",symbol", b",OTHER"] + [b",DEMO"] * 5))
        for raw, cfg, code in [
            (mixed, config(), "INSTRUMENT"), (BARS.replace(b",open", b""), config(), "SCHEMA"),
            (BARS.replace(b"01-06", b"01-05"), config(), "ORDER"),
            (BARS.replace(b",11,9,", b",8,9,"), config(), "BAR"),
            (BARS.replace(b",1000", b",NaN"), config(), "BAR"),
            (BARS.replace(b",1000", b",0"), config(), "BAR"),
            (BARS, config(start="2026-01-07"), "WARMUP"),
            (BARS, config(end="2026-01-13"), "RANGE")]:
            with self.subTest(code=code), self.assertRaises(InputError) as err:
                read_bars(raw, cfg)
            self.assertEqual(err.exception.code, code)
            if code == "BAR":
                self.assertIn("row 2", err.exception.detail)

    def test_invalid_fields(self):
        for value in (b"Infinity", b"-Infinity", b"sNaN", b"1_000", b" 1", b""):
            with self.subTest(value=value), self.assertRaises(InputError) as err:
                read_bars(BARS.replace(b"1000", value, 1), config())
            self.assertEqual(err.exception.code, "BAR")
            self.assertIn("row 2", err.exception.detail)
            self.assertIn("volume", err.exception.detail)

    def test_finite_exponent(self):
        result = read_bars(BARS.replace(b"1000", b"1e3"), config())
        self.assertEqual(result.days[0].volume, Decimal("1000"))

    def test_csv_shape(self):
        for row in (b"", b"2026-01-05,10", b"2026-01-05,10,11,9,10,1000,X", b'"bad'):
            with self.subTest(row=row), self.assertRaises(InputError) as err:
                read_bars(BARS.replace(BARS.splitlines()[1], row), config())
            self.assertEqual(err.exception.code, "SCHEMA")
            self.assertIn("row 2", err.exception.detail)

    def test_symbol_and_inclusive_range(self):
        raw = b"\xef\xbb\xbf" + BARS.replace(b"volume", b"volume,symbol").replace(
            b"1000", b"1000,DEMO")
        cfg = config(start="2026-01-09", end="2026-01-09")
        result = read_bars(raw, cfg)
        self.assertEqual(result.warnings, ("SESSION_CALENDAR_UNVERIFIED",))
        self.assertEqual([bar.date.day for bar in result.warmup], [6, 7, 8])
        self.assertEqual([bar.date.day for bar in result.days], [9])
        self.assertIsInstance(result.days[0].close, Decimal)
        with self.assertRaises(InputError) as err:
            read_bars(raw.replace(b"20,1000,DEMO", b"20,1000,demo"), cfg)
        self.assertEqual(err.exception.code, "INSTRUMENT")
        self.assertIn("row 7", err.exception.detail)
        self.assertIn("symbol", err.exception.detail)

    def test_missing_or_reversed_dates(self):
        for cfg in (config(start="2026-01-10"), config(end="2026-01-11"),
                    replace(config(), start=date(2026, 1, 12), end=date(2026, 1, 8))):
            with self.subTest(cfg=cfg), self.assertRaises(InputError) as err:
                window(cfg)
            self.assertEqual(err.exception.code, "RANGE")

    def test_invalid_utf8_reports_physical_line(self):
        for newline in (b"\n", b"\r\n", b"\r"):
            for bom in (b"", b"\xef\xbb\xbf"):
                raw = bom + BARS.replace(b"\n", newline)
                raw = raw.replace(b"01-07,12", b"01-07,\xff")
                with self.subTest(newline=newline, bom=bom), self.assertRaises(InputError) as err:
                    read_bars(raw, config())
                self.assertEqual(err.exception.code, "SCHEMA")
                self.assertIn("row 4", err.exception.detail)
