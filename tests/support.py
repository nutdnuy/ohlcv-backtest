import json
from pathlib import Path

from bt_config import Config, parse_config

SKILL = Path(__file__).resolve().parents[1] / "skills/ohlcv-backtest"
CONFIG = (SKILL / "assets/example.json").read_bytes()


def config(**changes: object) -> Config:
    values = json.loads(CONFIG)
    values.update(changes)
    return parse_config(json.dumps(values).encode())
