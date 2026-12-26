from collections import deque
from decimal import Context, ROUND_HALF_EVEN, localcontext
from itertools import islice

from bt_config import Config
from bt_data import Window


def targets(cfg: Config, w: Window) -> tuple[bool, ...]:
    """Decide each opening position from completed bars only."""
    closes = deque((bar.close for bar in w.warmup), maxlen=cfg.slow)
    positions = []
    with localcontext(Context(prec=34, rounding=ROUND_HALF_EVEN)):
        for bar in w.days:
            # Recompute so rounding from expired closes cannot affect later signals.
            slow_sum = sum(closes)
            fast_sum = sum(islice(reversed(closes), cfg.fast))
            positions.append(fast_sum * cfg.slow > slow_sum * cfg.fast)
            closes.append(bar.close)
    return tuple(positions)
