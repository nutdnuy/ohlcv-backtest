import json
import re
from dataclasses import dataclass, fields
from datetime import date
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo


class InputError(ValueError):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class Config:
    version: int
    source: str
    data_kind: str
    symbol: str
    venue: str
    asset_type: str
    currency: str
    timezone: str
    interval: str
    price_basis: str
    start: date
    end: date
    initial_cash: Decimal
    qty_step: Decimal
    fee_bps: Decimal
    slippage_bps: Decimal
    strategy: str
    fast: int
    slow: int


def _unique_keys(pairs):
    values = {}
    for key, value in pairs:
        if key in values:
            raise InputError("CONFIG", f"Duplicate key {key!r}")
        values[key] = value
    return values


def _date(value: str, key: str) -> date:
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise InputError("CONFIG", f"{key} must be a valid YYYY-MM-DD date")


def _decimal(value: str, key: str) -> Decimal:
    if re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", value):
        try:
            return Decimal(value)
        except InvalidOperation:
            pass
    raise InputError("CONFIG", f"{key} must be a plain decimal string")


def parse_config(raw: bytes) -> Config:
    try:
        values = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_keys)
    except InputError:
        raise
    except (ValueError, RecursionError) as error:
        raise InputError("CONFIG", "Invalid JSON") from error

    expected = {field.name for field in fields(Config)}
    if not isinstance(values, dict) or values.keys() != expected:
        raise InputError("CONFIG", "Expected an object with exactly the required keys")
    for field in fields(Config):
        required = int if field.type is int else str
        if type(values[field.name]) is not required:
            raise InputError("CONFIG", f"{field.name} must be a {required.__name__}")

    if values["version"] != 1 or values["interval"] != "1d":
        raise InputError("CONFIG", "Expected version 1 and interval 1d")
    if values["strategy"] != "sma_regime" or not 1 <= values["fast"] < values["slow"]:
        raise InputError("CONFIG", "Expected sma_regime with 1 <= fast < slow")

    for key in ("source", "venue", "symbol"):
        value = values[key]
        if not value.strip() or re.search(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff]", value):
            raise InputError("CONFIG", f"{key} must contain text without control characters")
    if values["data_kind"] not in ("example", "market"):
        raise InputError("CONFIG", "Expected data_kind example or market")
    if values["source"] == "synthetic-fixture" and values["data_kind"] != "example":
        raise InputError("CONFIG", "synthetic-fixture requires data_kind example")

    asset = values["asset_type"]
    if asset not in ("equity", "etf", "crypto_spot") or ":" in values["symbol"]:
        raise InputError("INSTRUMENT", "Unsupported asset_type or symbol")
    bases = ("raw",) if asset == "crypto_spot" else ("split_adjusted", "raw_no_actions")
    if values["price_basis"] not in bases:
        raise InputError("BASIS", f"Expected price_basis for {asset} in {bases}")

    if not re.fullmatch(r"[A-Z]{3,8}", values["currency"]):
        raise InputError("CONFIG", "currency must be 3 to 8 uppercase ASCII letters")
    try:
        ZoneInfo(values["timezone"])
    except (ValueError, KeyError, OSError) as error:
        raise InputError("CONFIG", "Invalid timezone") from error

    for key in ("start", "end"):
        values[key] = _date(values[key], key)
    if values["start"] > values["end"]:
        raise InputError("RANGE", "start must not be after end")

    for key in ("initial_cash", "qty_step", "fee_bps", "slippage_bps"):
        values[key] = _decimal(values[key], key)
    for key in ("initial_cash", "qty_step"):
        if values[key] <= 0:
            raise InputError("CONFIG", f"{key} must be positive")
    for key in ("fee_bps", "slippage_bps"):
        if not 0 <= values[key] < 10000:
            raise InputError("CONFIG", f"{key} must be in [0, 10000)")

    return Config(**values)
