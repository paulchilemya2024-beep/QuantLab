from dataclasses import dataclass
from datetime import date, timedelta
import csv
import math
import random
from pathlib import Path


@dataclass(frozen=True)
class Bar:
    date: date
    open: float
    close: float


def validate(bars: list[Bar]) -> list[Bar]:
    if len(bars) < 3:
        raise ValueError("At least three daily bars are required")
    if any(not math.isfinite(p) or p <= 0 for b in bars for p in (b.open, b.close)):
        raise ValueError("Prices must be finite and positive")
    if any(a.date >= b.date for a, b in zip(bars, bars[1:])):
        raise ValueError("Dates must be unique and strictly increasing")
    return bars


def read_csv(path: Path) -> list[Bar]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not {"date", "open", "close"}.issubset(reader.fieldnames or []):
            raise ValueError("CSV requires date,open,close columns (lowercase)")
        return validate([Bar(date.fromisoformat(r["date"]), float(r["open"]),
                             float(r["close"])) for r in reader])


def write_csv(path: Path, bars: list[Bar]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", "open", "close"])
        w.writerows((b.date.isoformat(), f"{b.open:.8f}", f"{b.close:.8f}") for b in bars)


def synthetic_bars(n: int = 760, seed: int = 42) -> list[Bar]:
    """Fictional weekday sessions, including exchange holidays. Not market evidence."""
    if n < 3:
        raise ValueError("At least three sessions required")
    rng = random.Random(seed)
    d, prior = date(2023, 1, 2), 100.0
    bars = []
    while len(bars) < n:
        if d.weekday() < 5:
            drift = 0.0002 + 0.0007 * math.sin(len(bars) / 60)
            opening = prior * math.exp(rng.gauss(0, .003))
            closing = opening * math.exp(rng.gauss(drift, .012))
            bars.append(Bar(d, round(opening, 8), round(closing, 8)))
            prior = closing
        d += timedelta(days=1)
    return validate(bars)
