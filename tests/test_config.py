import json
import unittest
from datetime import date
from decimal import Decimal as D

from bt_config import InputError, parse_config
from support import CONFIG, config


class TestConfig(unittest.TestCase):
    def test_identity_and_costs(self):
        c = config(symbol="NVDA")
        self.assertEqual((c.symbol, c.currency, c.fee_bps), ("NVDA", "USD", D("100")))
        self.assertEqual(config(asset_type="etf").asset_type, "etf")
        live = config(source="local-export", data_kind="market", price_basis="raw_no_actions")
        self.assertEqual(live.data_kind, "market")
        self.assertEqual(config(asset_type="crypto_spot", price_basis="raw",
                                qty_step="0.001").qty_step, D("0.001"))

    def test_invalid_config(self):
        for patch, code in [
            (dict(symbol="xyz:NVDA"), "INSTRUMENT"), (dict(asset_type="perp"), "INSTRUMENT"),
            (dict(price_basis="unknown"), "BASIS"), (dict(asset_type="crypto_spot"), "BASIS"),
            (dict(interval="5m"), "CONFIG"), (dict(fast=True), "CONFIG"),
            (dict(fast=3), "CONFIG"), (dict(qty_step="0"), "CONFIG"),
            (dict(fee_bps="NaN"), "CONFIG"), (dict(slippage_bps="10000"), "CONFIG"),
            (dict(timezone="Earth/Nowhere"), "CONFIG"), (dict(data_kind="market"), "CONFIG"),
            (dict(script="trade()"), "CONFIG")]:
            with self.subTest(patch=patch), self.assertRaises(InputError) as err:
                config(**patch)
            self.assertEqual(err.exception.code, code)

    def test_boundaries(self):
        c = config(start="2026-01-12", currency="ABCDEFGH", fee_bps="0",
                   slippage_bps="9999.999", fast=1, slow=2)
        self.assertEqual(c.start, c.end)
        self.assertEqual(c.end, date(2026, 1, 12))
        self.assertIsInstance(c.initial_cash, D)
        self.assertEqual(c.slippage_bps, D("9999.999"))

    def test_invalid_boundaries(self):
        for patch in [
            dict(version=True), dict(version=1.0), dict(slow=True), dict(fast=0),
            dict(strategy="other"), dict(source=" "), dict(venue="X\n"),
            dict(symbol="A:B"), dict(currency="usd"), dict(currency="AB"),
            dict(currency="ABCDEFGHI"), dict(start="20260108"), dict(end="2026-02-30"),
            dict(initial_cash=100), dict(initial_cash="0"), dict(qty_step="1e-3"),
            dict(fee_bps="-1"), dict(fee_bps="1,000"), dict(timezone="/tmp"),
            dict(timezone="UTC\0"), dict(price_basis="raw"), dict(asset_type=[]),
        ]:
            with self.subTest(patch=patch), self.assertRaises(InputError):
                config(**patch)
        with self.assertRaises(InputError) as error:
            config(start="2026-01-13")
        self.assertEqual(error.exception.code, "RANGE")

    def test_invalid_json(self):
        values = json.loads(CONFIG)
        del values["source"]
        for raw in [b"[]", b"{", b"\xff", json.dumps(values).encode(),
                    CONFIG.replace(b"{", b'{"version":1,')]:
            with self.subTest(raw=raw), self.assertRaises(InputError) as error:
                parse_config(raw)
            self.assertEqual(error.exception.code, "CONFIG")
            self.assertTrue(error.exception.detail)
