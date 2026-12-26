import json
from pathlib import Path

from bt_config import Config, parse_config
from bt_data import Window, read_bars

SKILL = Path(__file__).resolve().parents[1] / "skills/ohlcv-backtest"
BARS = (SKILL / "assets/example.csv").read_bytes()
CONFIG = (SKILL / "assets/example.json").read_bytes()


def config(**changes: object) -> Config:
    values = json.loads(CONFIG)
    values.update(changes)
    return parse_config(json.dumps(values).encode())


def window(cfg: Config) -> Window:
    return read_bars(BARS, cfg)
