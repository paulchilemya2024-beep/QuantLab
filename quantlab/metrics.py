from math import sqrt
from statistics import mean, stdev
from .backtest import Period


def summarize(periods: list[Period]) -> dict:
    if not periods:
        raise ValueError("Empty backtest")
    returns = [p.net_return for p in periods]
    vol = stdev(returns) if len(returns) > 1 else 0
    peak, drawdown = 1.0, 0.0
    for p in periods:
        peak = max(peak, p.equity)
        drawdown = max(drawdown, 1 - p.equity / peak)
    return {
        "sessions": len(periods),
        "total_return": periods[-1].equity - 1,
        "annualized_return": periods[-1].equity ** (252 / len(periods)) - 1,
        "annualized_volatility": vol * sqrt(252),
        "sharpe_zero_rf": mean(returns) / vol * sqrt(252) if vol > 1e-12 else None,
        "max_drawdown": drawdown,
        "position_changes": sum(p.turnover for p in periods),
        "exposure": mean(p.position for p in periods),
    }
