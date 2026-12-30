"""Descriptive market research, separated from execution/backtesting."""
import argparse
import csv
from datetime import date
from pathlib import Path
import hashlib
import json
import math
from statistics import mean, stdev, covariance, correlation

ASSETS = ('EUR_USD', 'GBP_USD')
MISSING = {'', '.', 'ND', 'NA', 'N/A'}
SAMPLE = Path(__file__).resolve().parents[1] / 'examples' / 'h10_fx_jan_feb_2000.csv'


def price(value):
    if value is None or value.strip().upper() in MISSING:
        return None
    p = float(value)
    if not math.isfinite(p) or p <= 0:
        raise ValueError('Exchange rates must be positive and finite')
    return p


def read_series(path, fields, date_field='date'):
    rows = {}
    with Path(path).open(newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        if not {date_field, *fields}.issubset(reader.fieldnames or []):
            raise ValueError(f'Missing required CSV columns: {date_field}, {fields}')
        last = None
        for row in reader:
            d = date.fromisoformat(row[date_field])
            if last is not None and d <= last:
                raise ValueError('Dates must be unique and strictly increasing')
            rows[d] = tuple(price(row[k]) for k in fields)
            last = d
    if not rows:
        raise ValueError('No observations')
    return rows


def merge_fred(eur_path, gbp_path):
    eur = read_series(eur_path, ('DEXUSEU',), 'observation_date')
    gbp = read_series(gbp_path, ('DEXUSUK',), 'observation_date')
    start, end = max(min(eur), min(gbp)), min(max(eur), max(gbp))
    common_span = sorted(d for d in set(eur) | set(gbp) if start <= d <= end)
    return {d: (eur.get(d, (None,))[0], gbp.get(d, (None,))[0]) for d in common_span}


def align_returns(rows, assets=ASSETS):
    """Skip shared closures, reset on one-sided missing values. Never forward-fill."""
    records, previous = [], None
    missing = [0] * len(assets)
    shared, partial, long_gap = 0, 0, 0
    for d, values in sorted(rows.items()):
        if len(values) != len(assets):
            raise ValueError('Observation dimension does not match asset names')
        for i, v in enumerate(values):
            missing[i] += v is None
        if all(v is None for v in values):
            shared += 1
            continue
        if any(v is None for v in values):
            partial += 1
            previous = None
            continue
        if previous:
            old_date, old = previous
            gap = (d - old_date).days
            if gap > 4:
                long_gap += 1
            else:
                simple = [n / o - 1 for n, o in zip(values, old)]
                logs = [math.log(n / o) for n, o in zip(values, old)]
                records.append({'start': str(old_date), 'end': str(d), 'calendar_days': gap,
                                **{f'{a}_return': r for a,r in zip(assets,simple)},
                                **{f'{a}_log_return': r for a,r in zip(assets,logs)}})
        previous = (d, values)
    if len(records) < 3:
        raise ValueError('At least three aligned returns required')
    quality = {'input_dates': len(rows), 'missing_per_asset': dict(zip(assets, missing)),
               'shared_missing_dates': shared, 'partial_missing_dates': partial,
               'excluded_gaps_over_4_days': long_gap, 'aligned_returns': len(records),
               'first_observation': str(min(rows)), 'last_observation': str(max(rows))}
    return records, quality


def corr(x, y):
    if len(x) < 2 or stdev(x) == 0 or stdev(y) == 0:
        return None
    return correlation(x, y)


def quantile(values, q):
    s = sorted(values)
    i = q * (len(s) - 1)
    lo, hi = math.floor(i), math.ceil(i)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


def describe(x, lag_pairs):
    vol = stdev(x)
    return {'mean_return': mean(x), 'sample_daily_volatility': vol,
            'annualized_volatility_252': vol * math.sqrt(252),
            'positive_fraction': sum(r > 0 for r in x) / len(x),
            'q05': quantile(x, .05), 'median': quantile(x, .5), 'q95': quantile(x, .95),
            'lag1_correlation': corr([a for a, _ in lag_pairs], [b for _, b in lag_pairs])}


def analyze(records, window=10):
    if window < 2:
        raise ValueError('Rolling window must be at least two')
    x = {a: [r[f'{a}_return'] for r in records] for a in ASSETS}
    stats = {}
    for a, series in x.items():
        pairs = [(series[i-1], series[i]) for i in range(1, len(series))
                 if records[i-1]['end'] == records[i]['start']]
        stats[a] = describe(series, pairs)
        for i, r in enumerate(records):
            segment = records[max(0, i-window+1):i+1]
            contiguous = all(p['end'] == q['start'] for p,q in zip(segment, segment[1:]))
            r[f'{a}_rolling_volatility'] = (stdev(series[i-window+1:i+1]) * math.sqrt(252)
                                           if i+1 >= window and contiguous else None)
    a, b = (x[k] for k in ASSETS)
    return {'assets': stats, 'pearson_return_correlation': corr(a,b),
            'sample_return_covariance': covariance(a,b), 'rolling_window': window}


def main():
    p = argparse.ArgumentParser(description='Descriptive FX research; no trading or forecasting')
    p.add_argument('--csv', type=Path, help='Combined date,EUR_USD,GBP_USD CSV')
    p.add_argument('--eur-csv', type=Path, help='Downloaded FRED DEXUSEU CSV')
    p.add_argument('--gbp-csv', type=Path, help='Downloaded FRED DEXUSUK CSV')
    p.add_argument('--window', type=int, default=10)
    p.add_argument('--out', type=Path, default=Path('reports/research'))
    args = p.parse_args()
    if args.eur_csv or args.gbp_csv:
        if args.csv or not (args.eur_csv and args.gbp_csv):
            p.error('Provide either --csv or both FRED CSV files')
        rows = merge_fred(args.eur_csv, args.gbp_csv)
        inputs = [args.eur_csv, args.gbp_csv]
        source = 'user_supplied_fred_files_unverified'
    else:
        src = args.csv or SAMPLE
        rows = read_series(src, ASSETS)
        inputs = [src]
        source = 'user_supplied_unverified' if args.csv else 'federal_reserve_h10_fixed_excerpt'
    records, quality = align_returns(rows)
    report = {'source': source, 'inputs': [{'name': f.name, 'sha256': hashlib.sha256(f.read_bytes()).hexdigest()} for f in inputs],
              'quality': quality, **analyze(records, args.window),
              'limitations': ['Descriptive sample only; no forecasting or executable prices',
                'Annualization assumes 252 comparable observation intervals',
                'Calendar gaps <=4 days are treated as one observation interval, not verified trading sessions',
                'Shared missing dates skipped; partial missing dates break continuity',
                'Correlation is not causation and may vary over time']}
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / 'aligned_returns.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)
    (args.out / 'summary.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
