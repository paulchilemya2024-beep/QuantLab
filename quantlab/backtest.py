from dataclasses import dataclass
from datetime import date
from .data import Bar, validate


@dataclass(frozen=True)
class Period:
    signal_date: date
    entry_date: date
    mark_date: date
    momentum: float
    position: int
    turnover: int
    asset_return: float
    cost_fraction: float
    net_return: float
    equity: float


def run(bars: list[Bar], lookback: int = 20, cost_bps: float = 10,
        benchmark: bool = False) -> list[Period]:
    """Observe close t-1, rebalance open t, value position at open t+1.

    Long/cash only. Flat initial position. Mark final equity without liquidation.
    Fees are charged on each position change before earning interval returns.
    """
    validate(bars)
    if not isinstance(lookback, int) or lookback < 1 or len(bars) < lookback + 3:
        raise ValueError("Insufficient history or invalid lookback")
    if not 0 <= cost_bps < 10000:
        raise ValueError("Cost must be >= 0 and < 10000 basis points")
    fee = cost_bps / 10000
    position, equity = 0, 1.0
    periods = []
    for i in range(lookback + 1, len(bars) - 1):
        momentum = bars[i - 1].close / bars[i - 1 - lookback].close - 1
        target = 1 if benchmark else int(momentum > 0)
        turnover = abs(target - position)
        asset = bars[i + 1].open / bars[i].open - 1
        cost = turnover * fee
        net = (1 - cost) * (1 + target * asset) - 1
        equity *= 1 + net
        periods.append(Period(bars[i-1].date, bars[i].date, bars[i+1].date,
                              momentum, target, turnover, asset, cost, net, equity))
        position = target
    return periods
