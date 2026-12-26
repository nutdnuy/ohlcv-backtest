import sys

if sys.version_info < (3, 11):
    sys.stderr.write('{"detail":"Use Python 3.11 or newer.","error":"CONFIG"}\n')
    raise SystemExit(2)

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import argparse
import os
from contextlib import suppress
from pathlib import Path

from bt_config import InputError, parse_config
from bt_data import read_bars
from bt_engine import simulate
from bt_report import json_bytes, render


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise InputError("CONFIG", message)


def _arguments(argv):
    parser = Parser(description="Validate daily bars or run an offline SMA backtest.",
                    allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("validate", "run"):
        sub = commands.add_parser(command, allow_abbrev=False)
        sub.add_argument("--config", type=Path, required=True)
        sub.add_argument("--bars", type=Path, required=True)
        if command == "run":
            sub.add_argument("--out", type=Path, required=True)
    return parser.parse_args(argv)


def _emit(data):
    try:
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
    except OSError:
        # Prevent a second failing flush during interpreter shutdown.
        if __name__ == "__main__":
            with open(os.devnull, "wb") as sink:
                os.dup2(sink.fileno(), sys.stdout.fileno())
        raise


def _write_run(destination, reports):
    try:
        destination.mkdir(parents=True, exist_ok=False)
    except FileExistsError as error:
        raise InputError("OUTPUT_EXISTS", f"Output already exists: {destination}") from error

    created = []
    try:
        for name, data in reports.items():
            path = destination / name
            with path.open("xb") as stream:
                created.append(path)
                stream.write(data)
        _emit(reports["summary.json"])
    except OSError:
        for path in created:
            with suppress(OSError):
                path.unlink()
        with suppress(OSError):
            destination.rmdir()
        raise


def main(argv: list[str]) -> int:
    try:
        args = _arguments(argv)
        config_raw = args.config.read_bytes()
        cfg = parse_config(config_raw)
        bars_raw = args.bars.read_bytes()
        window = read_bars(bars_raw, cfg)
        if args.command == "validate":
            result = {"status": "valid", "symbol": cfg.symbol, "start": cfg.start.isoformat(),
                      "end": cfg.end.isoformat(), "warmup_rows": len(window.warmup),
                      "evaluation_rows": len(window.days), "warnings": sorted(window.warnings)}
            _emit(json_bytes(result))
        else:
            strategy = simulate(cfg, window, "strategy")
            benchmark = simulate(cfg, window, "benchmark")
            reports = render(cfg, window, strategy, benchmark, config_raw, bars_raw)
            _write_run(args.out, reports)
        return 0
    except InputError as error:
        failure = {"error": error.code, "detail": error.detail}
    except OSError as error:
        failure = {"error": "IO", "detail": str(error)}
    except ArithmeticError:
        failure = {"error": "BAR", "detail": "Values exceed the supported arithmetic range."}
    sys.stderr.buffer.write(json_bytes(failure))
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
