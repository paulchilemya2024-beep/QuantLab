import argparse
import csv
from dataclasses import asdict
import json
import hashlib
from pathlib import Path
from .data import read_csv, synthetic_bars, write_csv
from .backtest import run
from .metrics import summarize


def save_periods(path, periods):
    rows = [asdict(p) for p in periods]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="Educational single-asset research backtest")
    parser.add_argument("--csv", type=Path, help="User-supplied adjusted daily price CSV")
    parser.add_argument("--lookback", type=int, default=20)
    parser.add_argument("--cost-bps", type=float, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--sessions", type=int, default=760)
    parser.add_argument("--out", type=Path, default=Path("reports/demo"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.csv:
        source = args.csv
        source_type = "user_supplied_unverified"
    else:
        source = args.out / "synthetic_prices.csv"
        write_csv(source, synthetic_bars(args.sessions, args.seed))
        source_type = "synthetic_not_market_data"
    bars = read_csv(source)
    strategy = run(bars, args.lookback, args.cost_bps)
    benchmark = run(bars, args.lookback, args.cost_bps, benchmark=True)
    save_periods(args.out / "strategy.csv", strategy)
    save_periods(args.out / "benchmark.csv", benchmark)
    summary = {"source": source_type, "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
               "first_date": str(bars[0].date), "last_date": str(bars[-1].date),
               "seed": args.seed if not args.csv else None,
               "lookback": args.lookback, "cost_bps": args.cost_bps,
               "strategy": summarize(strategy), "benchmark": summarize(benchmark),
               "assumptions": ["252 sessions/year", "zero risk-free rate and cash yield",
                  "fixed proportional cost per trade", "no terminal liquidation",
                  "no market impact or taxes", "not an out-of-sample experiment"]}
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
