from dataclasses import dataclass
from datetime import date
from decimal import Context, Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
from typing import Literal

from bt_config import Config, InputError
from bt_data import Window
from bt_signal import targets


@dataclass(frozen=True)
class Fill:
    signal_date: date | None
    fill_date: date
    side: str
    qty: Decimal
    fill_price: Decimal
    fee: Decimal


@dataclass(frozen=True)
class Ledger:
    fills: tuple[Fill, ...]
    equity: tuple[Decimal, ...]
    open_qty: Decimal


def _buy(cash: Decimal, step: Decimal, price: Decimal, rate: Decimal,
         day: date) -> tuple[Decimal, Decimal, Decimal]:
    # Floor the exact ratio so a rounded quotient cannot cross a step boundary.
    step_cost = Fraction(step) * Fraction(price) * (1 + Fraction(rate))
    steps = Fraction(cash) // step_cost
    while steps:
        # Keep the quantity an exact multiple even for large step counts.
        with localcontext() as sizing:
            sizing.prec = len(Decimal(steps).as_tuple().digits) + len(step.as_tuple().digits)
            qty = steps * step
        gross = qty * price
        fee = gross * rate
        remaining = cash - (gross + fee)
        if remaining >= 0:
            return qty, fee, remaining
        # Rounded execution costs can exceed the exact budget at the boundary.
        steps -= -(Fraction(remaining) // step_cost)
    raise InputError("INSUFFICIENT_CASH", f"{day}: cannot buy one quantity step")


def simulate(cfg: Config, w: Window, portfolio: Literal["strategy", "benchmark"]) -> Ledger:
    positions = targets(cfg, w) if portfolio == "strategy" else (True,) * len(w.days)
    cash = cfg.initial_cash
    qty = Decimal(0)
    fills = []
    equity = []
    previous_date = w.warmup[-1].date if portfolio == "strategy" else None

    with localcontext(Context(prec=34, rounding=ROUND_HALF_EVEN)):
        rate = cfg.fee_bps / 10000
        slippage = cfg.slippage_bps / 10000
        for bar, hold in zip(w.days, positions, strict=True):
            if hold and not qty:
                price = bar.open * (1 + slippage)
                qty, fee, cash = _buy(cash, cfg.qty_step, price, rate, bar.date)
                fills.append(Fill(previous_date, bar.date, "BUY", qty, price, fee))
            elif not hold and qty:
                price = bar.open * (1 - slippage)
                gross = qty * price
                fee = gross * rate
                cash += gross - fee
                fills.append(Fill(previous_date, bar.date, "SELL", qty, price, fee))
                qty = Decimal(0)
            equity.append(cash + qty * bar.close)
            previous_date = bar.date

    return Ledger(tuple(fills), tuple(equity), qty)
