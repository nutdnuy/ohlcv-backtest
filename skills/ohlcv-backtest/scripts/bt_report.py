import csv
import hashlib
import json
from decimal import Context, Decimal, ROUND_HALF_EVEN, localcontext
from io import StringIO

from bt_config import Config
from bt_data import Window
from bt_engine import Ledger


def json_bytes(value: dict) -> bytes:
    text = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return (text + "\n").encode("utf-8", errors="backslashreplace")


def _number(value: Decimal) -> str:
    if not value:
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _metrics(ledger: Ledger, initial: Decimal) -> dict:
    with localcontext(Context(prec=34, rounding=ROUND_HALF_EVEN)):
        peak = initial
        drawdown = Decimal(0)
        for value in ledger.equity:
            peak = max(peak, value)
            drawdown = min(drawdown, value / peak - 1)
        ending = ledger.equity[-1]
        return {
            "ending_equity": _number(ending),
            "total_return": _number(ending / initial - 1),
            "max_drawdown": _number(drawdown),
            "fees_paid": _number(sum((fill.fee for fill in ledger.fills), Decimal(0))),
            "closed_trades": sum(fill.side == "SELL" for fill in ledger.fills),
            "open_qty": _number(ledger.open_qty),
        }


def _csv(header, rows) -> bytes:
    stream = StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def render(cfg: Config, w: Window, strategy: Ledger, benchmark: Ledger,
           config_raw: bytes, bars_raw: bytes) -> dict[str, bytes]:
    warnings = sorted(w.warnings)
    summary = {
        "status": "ok", "data_kind": cfg.data_kind, "currency": cfg.currency,
        "warnings": warnings, "strategy": _metrics(strategy, cfg.initial_cash),
        "benchmark": _metrics(benchmark, cfg.initial_cash),
    }
    manifest = {
        "engine_version": "0.1.0", "config": json.loads(config_raw.decode("utf-8-sig")),
        "config_sha256": hashlib.sha256(config_raw).hexdigest(),
        "bars_sha256": hashlib.sha256(bars_raw).hexdigest(),
        "warmup_rows": len(w.warmup), "evaluation_rows": len(w.days), "warnings": warnings,
    }
    fills = (
        (name, fill.signal_date, fill.fill_date, fill.side,
         _number(fill.qty), _number(fill.fill_price), _number(fill.fee))
        for name, ledger in (("strategy", strategy), ("benchmark", benchmark))
        for fill in ledger.fills
    )
    equities = (
        (bar.date, _number(a), _number(b))
        for bar, a, b in zip(w.days, strategy.equity, benchmark.equity, strict=True)
    )
    return {
        "summary.json": json_bytes(summary), "manifest.json": json_bytes(manifest),
        "fills.csv": _csv(("portfolio", "signal_date", "fill_date", "side", "qty",
                           "fill_price", "fee"), fills),
        "equity.csv": _csv(("date", "strategy", "benchmark"), equities),
    }
