import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from io import StringIO

from bt_config import Config, InputError, _date

COLUMNS = ["date", "open", "high", "low", "close", "volume"]


@dataclass(frozen=True)
class Bar:
    date: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal


@dataclass(frozen=True)
class Window:
    warmup: tuple[Bar, ...]
    days: tuple[Bar, ...]
    warnings: tuple[str, ...]


def _parse_bar(row: list[str], line: int) -> Bar:
    try:
        day = _date(row[0], "date")
    except InputError as error:
        raise InputError("BAR", f"row {line}: {error.detail}") from error

    values = []
    for name, value in zip(COLUMNS[1:], row[1:]):
        try:
            number = Decimal(value)
        except InvalidOperation as error:
            raise InputError("BAR", f"row {line}: invalid {name}") from error
        if not number.is_finite() or "_" in value or value.strip() != value:
            raise InputError("BAR", f"row {line}: {name} must be a finite decimal")
        values.append(number)

    bar = Bar(day, *values)
    if bar.low <= 0:
        raise InputError("BAR", f"row {line}: low must be positive")
    if bar.low > min(bar.open, bar.close):
        raise InputError("BAR", f"row {line}: low exceeds open or close")
    if bar.high < max(bar.open, bar.close):
        raise InputError("BAR", f"row {line}: high below open or close")
    if bar.volume <= 0:
        raise InputError("BAR", f"row {line}: volume must be positive")
    return bar


def read_bars(raw: bytes, cfg: Config) -> Window:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        # utf-8-sig strips the BOM before reporting the byte offset.
        prefix = error.object[:error.start]
        line = prefix.replace(b"\r\n", b"\n").replace(b"\r", b"\n").count(b"\n") + 1
        raise InputError("SCHEMA", f"row {line}: expected UTF-8 CSV") from error

    reader = csv.reader(StringIO(text, newline=""), strict=True)
    bars = []
    lines = []
    line = 1
    try:
        header = next(reader, [])
        if header not in (COLUMNS, COLUMNS + ["symbol"]):
            raise InputError("SCHEMA", "row 1: expected date,open,high,low,close,volume[,symbol]")
        has_symbol = header[-1] == "symbol"
        line = reader.line_num + 1
        for row in reader:
            if len(row) != len(header):
                raise InputError("SCHEMA", f"row {line}: expected {len(header)} fields")
            if has_symbol and row[-1] != cfg.symbol:
                raise InputError("INSTRUMENT", f"row {line}: symbol does not match config")
            bar = _parse_bar(row, line)
            if bars and bar.date <= bars[-1].date:
                raise InputError("ORDER", f"row {line}: date must increase strictly")
            bars.append(bar)
            lines.append(line)
            line = reader.line_num + 1
    except csv.Error as error:
        raise InputError("SCHEMA", f"row {line}: {error}") from error

    if cfg.start > cfg.end:
        raise InputError("RANGE", "start must not be after end")
    dates = [bar.date for bar in bars]
    for name, boundary in (("start", cfg.start), ("end", cfg.end)):
        if boundary not in dates:
            raise InputError("RANGE", f"{name} date {boundary} missing from CSV")
    start = dates.index(cfg.start)
    end = dates.index(cfg.end)
    first = start - cfg.slow
    if first < 0:
        raise InputError("WARMUP", f"Expected {cfg.slow} bars before start, found {start}")

    warnings = []
    if cfg.asset_type == "crypto_spot":
        for index in range(first + 1, end + 1):
            if (dates[index] - dates[index - 1]).days != 1:
                raise InputError("GAP", f"row {lines[index]}: date gap after {dates[index - 1]}")
    else:
        warnings.append("SESSION_CALENDAR_UNVERIFIED")
    if not has_symbol:
        warnings.append("SYMBOL_DECLARED_ONLY")
    return Window(tuple(bars[first:start]), tuple(bars[start:end + 1]), tuple(warnings))
