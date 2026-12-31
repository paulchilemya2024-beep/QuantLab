"""Retrospective robustness diagnostics on a distinct historical evaluation period."""
import argparse
import hashlib
import json
import math
import random
from pathlib import Path
from statistics import NormalDist, covariance, mean, median, stdev, variance
from .portfolio import ASSETS, ROOT, STRATEGIES, load_data, walk_forward, dot, tail_risk, write_rows, summarize
from .research import quantile

HOLDOUT = ROOT / 'h10_fx_2002_2003.csv'
WINDOW, REBALANCE, BLOCK, SEED = 120, 20, 10, 42


def factor_fit(y, factor):
    """OLS intercept and beta; a zero-variance factor is not identifiable."""
    if len(y) != len(factor) or len(y) < 3 or variance(factor) <= 1e-18:
        raise ValueError('Factor needs matched observations and nonzero variance')
    beta = covariance(y,factor)/variance(factor)
    return mean(y)-beta*mean(factor),beta


def regime(history, lookback=20):
    if len(history)<lookback*2 or lookback<2:
        raise ValueError('Insufficient regime history')
    latest=stdev(history[-lookback:])
    # The reference includes only completed rolling windows prior to the most recent 20 observations.
    reference=median(stdev(history[i-lookback:i]) for i in range(lookback,len(history)-lookback+1))
    return ('high' if latest>reference else 'low'),latest,reference


def ewma_vol(returns, decay=.94):
    """RiskMetrics-style zero-mean EWMA second moment, initialized on first 20 observations."""
    if len(returns)<20 or not 0<decay<1:
        raise ValueError('EWMA needs 20 observations and decay in (0,1)')
    v=mean(r*r for r in returns[:20])
    for r in returns[20:]:
        v=decay*v+(1-decay)*r*r
    return math.sqrt(v)


def block_bootstrap(differences, block=BLOCK, repetitions=2000, seed=SEED):
    """Circular paired moving-block bootstrap of already evaluated return differences."""
    n=len(differences)
    if not 1<=block<=n or repetitions<100 or any(not math.isfinite(x) for x in differences):
        raise ValueError('Invalid block size, sample or repetitions')
    rng=random.Random(seed)
    draws=[]
    for _ in range(repetitions):
        sample=[]
        while len(sample)<n:
            start=rng.randrange(n)
            sample.extend(differences[(start+j)%n] for j in range(block))
        draws.append(mean(sample[:n])*252)
    return {'observed_annualized_mean_difference':mean(differences)*252,
            'percentile_95_low':quantile(draws,.025),'percentile_95_high':quantile(draws,.975),
            'block_length':block,'resamples':repetitions}


def execution_proxy(turnover, vol_ratio, base_bps=10, impact_bps=5):
    """Hypothetical volatility/turnover-based cost, not fitted to actual spreads or order fills."""
    if (not all(math.isfinite(x) for x in (turnover,vol_ratio,base_bps,impact_bps))
            or not 0<=turnover<=1.000000001 or min(vol_ratio,base_bps,impact_bps)<0):
        raise ValueError('Invalid execution assumptions')
    return turnover*(base_bps+impact_bps*vol_ratio*math.sqrt(turnover))/10000


def reprice(path, ratios, base_bps, impact_bps=0):
    if len(path)!=len(ratios):
        raise ValueError('Path and risk ratio lengths differ')
    rows=[]
    equity=1.0
    for r,ratio in zip(path,ratios):
        cost=execution_proxy(r['turnover'],ratio,base_bps,impact_bps)
        if cost>=1:
            raise ValueError('Unrealistic cost >= full wealth')
        net=(1-cost)*(1+r['gross_return'])-1
        equity*=1+net
        rows.append({**r,'cost_fraction':cost,'net_return':net,'equity':equity})
    return rows


def diagnostics(records, base, window=WINDOW):
    """Compute factor attribution and daily risk diagnostics with strictly prior estimation inputs."""
    vectors=[tuple(row[f'{a}_return'] for a in ASSETS) for row in records]
    factors=[(r[1]+r[2])/2 for r in vectors]  # leave EUR out of its explanatory factor
    basket=[mean(r) for r in vectors]; eur=[r[0] for r in vectors]
    factor_rows,risk_rows,ratios=[],[],[]
    n=NormalDist().inv_cdf(.95)
    for j,i in enumerate(range(window+1,len(records))):
        r=records[i]
        hist=slice(i-window-1,i-1)
        last=records[i-2]['end']
        if last>=r['start']:
            raise ValueError('History must end strictly before evaluation origin')
        alpha,beta=factor_fit(eur[hist],factors[hist])
        regime_name,latest,reference=regime(basket[hist])
        ratio=latest/reference if reference>1e-12 else 1.0
        ratios.append(ratio)
        # Attribution uses the contemporaneous realized factor. This is NOT a forecast.
        explained=alpha+beta*factors[i]
        factor_rows.append({'as_of':r['start'],'end':r['end'],'last_training_end':last,
                            'alpha_daily':alpha,'beta':beta,'regime':regime_name,
                            'factor_return':factors[i],'eur_return':eur[i],
                            'conditional_fitted_return':explained,'residual':eur[i]-explained,
                            'vol_ratio':ratio})
        for strategy in STRATEGIES:
            pos=base['paths'][strategy][j]
            if pos['start']!=r['start'] or pos['end']!=r['end']:
                raise ValueError('Portfolio/risk alignment mismatch')
            w=tuple(pos[f'weight_{a}'] for a in ASSETS)
            hypothetical=[dot(w,x) for x in vectors[hist]]
            historical=tail_risk([-x for x in hypothetical])
            ewma=ewma_vol(hypothetical)
            loss=-pos['gross_return']
            # Zero-mean normal approximation; portfolio fitted with current weights on trailing asset vectors.
            normal_var=n*ewma
            risk_rows.append({'as_of':r['start'],'end':r['end'],'last_training_end':last,
                              'strategy':strategy,'regime':regime_name,'gross_loss':loss,
                              'historical_var':historical['var'],'historical_es':historical['expected_shortfall'],
                              'ewma_normal_var':normal_var,'historical_breach':loss>historical['var'],
                              'ewma_breach':loss>normal_var})
    return factor_rows,risk_rows,ratios


def run(records, repetitions=2000, seed=SEED):
    base=walk_forward(records,window=WINDOW,rebalance=REBALANCE,cost_bps=10,scenarios=100,seed=seed)
    factor_rows,risk_rows,ratios=diagnostics(records,base)
    sensitivity=[]
    for name,bps,impact in [('zero',0,0),('base',10,0),('25bps',25,0),('50bps',50,0),('vol_turnover_proxy',10,5)]:
        for strategy,path in base['paths'].items():
            result=summarize(reprice(path,ratios,bps,impact))
            sensitivity.append({'scenario':name,'base_bps':bps,'impact_bps':impact,'strategy':strategy,**result})
    benchmark=base['paths']['equal_weight']
    bootstrap={}
    for strategy in STRATEGIES[1:]:
        diff=[a['net_return']-b['net_return'] for a,b in zip(base['paths'][strategy],benchmark,strict=True)]
        # Fixed 5/10/20 sensitivity; never select the interval that looks best.
        bootstrap[strategy]={str(block):block_bootstrap(diff,block,repetitions,seed) for block in (5,10,20)}
    risk_summary=[]
    for s in STRATEGIES:
        for name in ('all','low','high'):
            selected=[r for r in risk_rows if r['strategy']==s and (name=='all' or r['regime']==name)]
            if selected:
                risk_summary.append({'strategy':s,'regime':name,'observations':len(selected),
                                     'historical_breaches':sum(r['historical_breach'] for r in selected),
                                     'ewma_breaches':sum(r['ewma_breach'] for r in selected),
                                     'average_historical_var':mean(r['historical_var'] for r in selected),
                                     'average_ewma_var':mean(r['ewma_normal_var'] for r in selected)})
    factor_summary={}
    for name in ('all','low','high'):
        selected=[r for r in factor_rows if name=='all' or r['regime']==name]
        if selected:
            factor_summary[name]={'observations':len(selected),'mean_beta':mean(r['beta'] for r in selected),
                                  'mean_residual':mean(r['residual'] for r in selected),
                                  'residual_rmse':math.sqrt(mean(r['residual']**2 for r in selected))}
    return {'base':base,'factor_rows':factor_rows,'risk_rows':risk_rows,'sensitivity':sensitivity,
            'bootstrap':bootstrap,'risk_summary':risk_summary,'factor_summary':factor_summary}


def main():
    p=argparse.ArgumentParser(description='Advanced retrospective robustness study')
    p.add_argument('--csv',type=Path,default=HOLDOUT,help='Three USD-quoted FX series; default distinct 2002–2003 excerpt')
    p.add_argument('--repetitions',type=int,default=2000)
    p.add_argument('--seed',type=int,default=SEED)
    p.add_argument('--out',type=Path,default=Path('reports/robustness'))
    args=p.parse_args()
    records,quality=load_data(args.csv)
    result=run(records,args.repetitions,args.seed)
    args.out.mkdir(parents=True,exist_ok=True)
    for name,key in [('factor_attribution.csv','factor_rows'),('daily_risk.csv','risk_rows'),('sensitivity.csv','sensitivity')]:
        write_rows(args.out/name,result[key])
    write_rows(args.out/'paths.csv',[r for path in result['base']['paths'].values() for r in path])
    summary={'source':'federal_reserve_h10_2002_2003' if args.csv.resolve()==HOLDOUT.resolve() else 'user_supplied_unverified',
             'input_sha256':hashlib.sha256(args.csv.read_bytes()).hexdigest(),'quality':quality,
             'settings':{'window':WINDOW,'rebalance':REBALANCE,'grid_step':5,'gamma':5,'base_cost_bps':10,
                         'ewma_decay':.94,'confidence':.95,'factor':'mean GBP/AUD return excluding EUR',
                         'bootstrap_repetitions':args.repetitions,'seed':args.seed},
             'evaluation_start':result['factor_rows'][0]['as_of'],'evaluation_end':result['factor_rows'][-1]['end'],
             'strategies':result['base']['summary'],'factor_summary':result['factor_summary'],
             'risk_summary':result['risk_summary'],'bootstrap':result['bootstrap'],
             'execution_sensitivity':result['sensitivity'],
             'limitations':['Distinct historical period, not a prospective or untouched future sample',
                            'V0.4 allocation parameters frozen; new diagnostics exploratory',
                            'Contemporaneous factor attribution is explanatory, not a prediction or causal identification',
                            'VaR uses gross mark returns, not actual fill prices; release times/carry unverified',
                            'Bootstrap conditions on realized strategy paths and assumes approximate stationarity; no refitting',
                            'Cost/impact coefficients hypothetical; no order book, volume, or measured spread data']}
    (args.out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    main()
