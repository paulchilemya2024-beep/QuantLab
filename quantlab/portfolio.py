"""Educational multi-asset portfolio optimization and risk, not live trading."""
import argparse
import csv
import hashlib
import json
import math
import random
from pathlib import Path
from statistics import mean, stdev, covariance
from .research import read_series, align_returns

ASSETS = ('EUR_USD', 'GBP_USD', 'AUD_USD')
ROOT = Path(__file__).resolve().parents[1] / 'examples'
PAIR = ROOT / 'h10_fx_2000_2001.csv'
AUD = ROOT / 'h10_aud_2000_2001.csv'
STRATEGIES = ('equal_weight', 'min_variance', 'mean_variance')


def load_data(path=None):
    if path:
        return align_returns(read_series(path, ASSETS), ASSETS)
    left = read_series(PAIR, ASSETS[:2])
    right = read_series(AUD, ASSETS[2:])
    if set(left) != set(right):
        raise ValueError('Bundled sample dates do not match')
    return align_returns({d: left[d] + right[d] for d in left}, ASSETS)


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def moments(returns):
    if len(returns) < 2:
        raise ValueError('At least two observations required')
    columns = list(zip(*returns, strict=True))
    return tuple(mean(c) for c in columns), tuple(tuple(covariance(a,b) for b in columns) for a in columns)


def variance(weights, cov):
    return max(0.0, dot(weights, [dot(row,weights) for row in cov]))


def allocations(n, step=5):
    """Enumerate a long-only simplex grid, including concentrated portfolios."""
    if not isinstance(step,int) or step < 1 or 100 % step or n < 1 or n > 4:
        raise ValueError('Step must divide 100; grid supports 1–4 assets')
    units = 100//step
    def generate(k,remaining):
        if k == 1:
            yield (remaining,)
        else:
            for i in range(remaining+1):
                for tail in generate(k-1,remaining-i):
                    yield (i,*tail)
    return [tuple(i/units for i in w) for w in generate(n,units)]


def optimize(mu, cov, grid, gamma=5.0):
    if not math.isfinite(gamma) or gamma <= 0:
        raise ValueError('Risk aversion gamma must be positive and finite')
    # For a daily horizon, multiplying both terms by 252 leaves the chosen utility unchanged.
    candidates = [{'weights':w,'expected_return_252':252*dot(w,mu),
                   'variance_252':252*variance(w,cov)} for w in grid]
    minvar = min(candidates,key=lambda c:(c['variance_252'],-c['expected_return_252']))
    utility = max(candidates,key=lambda c:c['expected_return_252']-.5*gamma*c['variance_252'])
    frontier, best = [], -math.inf
    for c in sorted(candidates,key=lambda c:(c['variance_252'],-c['expected_return_252'])):
        if c['expected_return_252'] > best + 1e-12:
            frontier.append({**c,'volatility_252':math.sqrt(c['variance_252'])})
            best = c['expected_return_252']
    return minvar['weights'],utility['weights'],frontier


def tail_risk(losses, confidence=.95):
    """Empirical inverse-CDF VaR and upper-tail integral ES, fractional boundary mass."""
    if not 0 < confidence < 1 or not losses or any(not math.isfinite(x) for x in losses):
        raise ValueError('Invalid loss sample or confidence')
    ordered = sorted(losses)
    n = len(ordered)
    var = ordered[min(n-1,max(0,math.ceil(confidence*n)-1))]
    mass = (1-confidence)*n
    whole = min(n,math.floor(mass))
    descending = ordered[::-1]
    numerator = sum(descending[:whole])
    if whole < n:
        numerator += (mass-whole)*descending[whole]
    return {'var':var,'expected_shortfall':numerator/mass,'effective_tail_observations':mass}


def risk_estimate(weights, returns, mu, cov, confidence=.95, scenarios=5000, seed=42):
    hist = tail_risk([-dot(weights,r) for r in returns],confidence)
    # A linear portfolio of jointly normal returns is normal with mean w·mu and variance w'Σw.
    rng = random.Random(seed)
    center, sigma = dot(weights,mu), math.sqrt(variance(weights,cov))
    simulated = tail_risk([-rng.gauss(center,sigma) for _ in range(scenarios)],confidence)
    return {'historical':hist,'normal_monte_carlo':simulated}


def summarize(rows):
    net = [r['net_return'] for r in rows]
    peak, dd = 1.0,0.0
    for r in rows:
        peak = max(peak,r['equity'])
        dd = max(dd,1-r['equity']/peak)
    sd = stdev(net) if len(net)>1 else 0.0
    return {'periods':len(rows),'total_return':rows[-1]['equity']-1,
            'annualized_volatility':sd*math.sqrt(252),
            'sharpe_zero_rf':mean(net)*math.sqrt(252)/sd if sd>1e-12 else None,
            'max_drawdown':dd,'one_way_turnover':sum(r['turnover'] for r in rows),
            'total_cost_fraction_sum':sum(r['cost_fraction'] for r in rows)}


def walk_forward(records, window=120, rebalance=20, step=5, gamma=5.0, cost_bps=10,
                 scenarios=5000, confidence=.95, seed=42):
    if (window<30 or rebalance<1 or len(records)<=window+1 or not 0<=cost_bps<10000
            or scenarios<100 or not 0<confidence<1):
        raise ValueError('Invalid window, cost, data length, confidence or simulation size')
    if any(a['end']!=b['start'] for a,b in zip(records,records[1:])):
        raise ValueError('Portfolio experiment requires contiguous aligned intervals; inspect data gaps')
    if any(r['start']>=r['end'] for r in records):
        raise ValueError('Chronological positive-length intervals required')
    returns = [tuple(r[f'{a}_return'] for a in ASSETS) for r in records]
    if any(not math.isfinite(x) or x<=-1 for r in returns for x in r):
        raise ValueError('Invalid asset return')
    grid = allocations(len(ASSETS),step)
    equal = (1/len(ASSETS),)*len(ASSETS)
    positions = {k:None for k in STRATEGIES}
    equity = {k:1.0 for k in STRATEGIES}
    paths = {k:[] for k in STRATEGIES}
    audit, risk_rows = [],[]
    first_frontier = None
    first_estimates = None
    for i in range(window+1,len(records)):
        r, asset = records[i], returns[i]
        rebalanced = (i-(window+1))%rebalance==0
        if rebalanced:
            # Conservative purge: the immediately preceding interval ends at today's start.
            history = returns[i-window-1:i-1]
            last = records[i-2]['end']
            if not last < r['start']:
                raise ValueError('Training interval overlaps allocation origin')
            mu,cov = moments(history)
            minvar,utility,frontier = optimize(mu,cov,grid,gamma)
            targets = dict(zip(STRATEGIES,(equal,minvar,utility)))
            audit.append({'as_of':r['start'],'last_training_end':last,'training_rows':window,
                          'weights':targets,'mean_daily':mu,'covariance_daily':cov})
            if first_frontier is None:
                first_frontier = frontier
                first_estimates = {'as_of':r['start'],'last_training_end':last,'weights':targets,
                                   'mean_daily':mu,'covariance_daily':cov}
        for k in STRATEGIES:
            before = positions[k]
            w = targets[k] if rebalanced else before
            # Initial acquisition charges full notional; later costs use half-L1 one-way turnover.
            turnover = (1.0 if before is None else .5*sum(abs(a-b) for a,b in zip(w,before))) if rebalanced else 0.0
            cost = turnover*cost_bps/10000
            gross = dot(w,asset)
            net = (1-cost)*(1+gross)-1
            equity[k] *= 1+net
            # Let weights drift with relative asset returns; no artificial daily rebalancing.
            positions[k] = tuple(a*(1+b)/(1+gross) for a,b in zip(w,asset))
            paths[k].append({'start':r['start'],'end':r['end'],'strategy':k,'rebalanced':rebalanced,
                             **{f'weight_{a}':v for a,v in zip(ASSETS,w)},'turnover':turnover,
                             'cost_fraction':cost,'gross_return':gross,'net_return':net,'equity':equity[k]})
            if rebalanced:
                risk = risk_estimate(w,history,mu,cov,confidence,scenarios,seed+len(audit))
                risk_rows.append({'as_of':r['start'],'label_date':r['end'],'strategy':k,
                                  'historical_var':risk['historical']['var'],
                                  'historical_es':risk['historical']['expected_shortfall'],
                                  'mc_var':risk['normal_monte_carlo']['var'],
                                  'mc_es':risk['normal_monte_carlo']['expected_shortfall'],
                                  'realized_gross_loss':-gross,'historical_breach':-gross>risk['historical']['var'],
                                  'mc_breach':-gross>risk['normal_monte_carlo']['var']})
    stress = {'common_usd_strengthening':(-.05,-.05,-.05),'eur_specific_shock':(-.10,0,0),
              'aud_specific_shock':(0,0,-.10)}
    return {'paths':paths,'audit':audit,'risk_rows':risk_rows,'frontier':first_frontier,
            'initial_estimates':first_estimates,'summary':{k:summarize(v) for k,v in paths.items()},
            'stress_tests':{name:{k:dot(w,shock) for k,w in first_estimates['weights'].items()} for name,shock in stress.items()}}


def write_rows(path,rows):
    with path.open('w',newline='',encoding='utf-8') as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def main():
    p = argparse.ArgumentParser(description='Retrospective portfolio research, no execution advice')
    p.add_argument('--csv',type=Path,help='Custom date,EUR_USD,GBP_USD,AUD_USD CSV')
    p.add_argument('--window',type=int,default=120)
    p.add_argument('--rebalance',type=int,default=20)
    p.add_argument('--step',type=int,default=5)
    p.add_argument('--gamma',type=float,default=5)
    p.add_argument('--cost-bps',type=float,default=10)
    p.add_argument('--scenarios',type=int,default=5000)
    p.add_argument('--confidence',type=float,default=.95)
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--out',type=Path,default=Path('reports/portfolio'))
    args=p.parse_args()
    records,quality=load_data(args.csv)
    settings={k:getattr(args,k) for k in ('window','rebalance','step','gamma','cost_bps','scenarios','confidence','seed')}
    result=walk_forward(records,**settings)
    args.out.mkdir(parents=True,exist_ok=True)
    write_rows(args.out/'paths.csv',[r for rows in result['paths'].values() for r in rows])
    write_rows(args.out/'risk_forecasts.csv',result['risk_rows'])
    write_rows(args.out/'efficient_frontier.csv',[{**{a:w for a,w in zip(ASSETS,c['weights'])},'expected_return_252':c['expected_return_252'],'volatility_252':c['volatility_252']} for c in result['frontier']])
    risk=result['risk_rows']
    inputs=[args.csv] if args.csv else [PAIR,AUD]
    summary={'source':'user_supplied_unverified' if args.csv else 'federal_reserve_h10_2000_2001',
             'inputs':[{ 'name':f.name,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in inputs],
             'assets':ASSETS,'quality':quality,'settings':settings,'grid_size':len(allocations(len(ASSETS),args.step)),
             'strategies':result['summary'],'initial_estimates':result['initial_estimates'],
             'stress_tests':result['stress_tests'],'frontier_points':len(result['frontier']),
             'risk_breaches':{k:{'forecasts':sum(r['strategy']==k for r in risk),
                                'historical':sum(r['historical_breach'] for r in risk if r['strategy']==k),
                                'normal_mc':sum(r['mc_breach'] for r in risk if r['strategy']==k)} for k in STRATEGIES},
             'limitations':['Illustrative FX spot mark-to-mark; not executable prices or point-in-time availability',
                            'Long-only USD-quoted currencies, no interest/carry, leverage, or terminal liquidation',
                            'Fixed cost on one-way traded fraction; excludes bid/ask spread and market impact beyond proxy',
                            'Estimated means/covariance and normal tails are uncertain; small historical tail sample',
                            'Annualization assumes 252 comparable intervals; no independent holdout']}
    (args.out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    (args.out/'rebalance_audit.json').write_text(json.dumps(result['audit'],indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    main()
