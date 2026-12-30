"""Educational FX return forecasts, expanding-window evaluation, no trading."""
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, stdev
import argparse
import csv
import hashlib
import json
import math
from .research import ASSETS, align_returns, read_series

SAMPLE = Path(__file__).resolve().parents[1] / 'examples' / 'h10_fx_2000_2001.csv'
FEATURES = ('eur_last', 'gbp_last', 'eur_mean_5', 'gbp_mean_5', 'eur_vol_5', 'gbp_vol_5')


@dataclass(frozen=True)
class Example:
    as_of: str
    label_date: str
    x: tuple
    y: float


def examples(records):
    result = []
    for i in range(4, len(records)-1):
        history, future = records[i-4:i+1], records[i+1]
        if any(a['end'] != b['start'] for a,b in zip(history, history[1:]+[future])):
            continue
        eur = [r['EUR_USD_return'] for r in history]
        gbp = [r['GBP_USD_return'] for r in history]
        result.append(Example(history[-1]['end'], future['end'],
                              (eur[-1], gbp[-1], mean(eur), mean(gbp), stdev(eur), stdev(gbp)),
                              future['EUR_USD_return']))
    return result


def scale_fit(xs):
    columns = list(zip(*xs))
    return tuple(mean(c) for c in columns), tuple(stdev(c) or 1.0 for c in columns)


def transform(x, scaler):
    centers, scales = scaler
    return (1.0, *((v-m)/s for v,m,s in zip(x,centers,scales)))


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def sigmoid(z):
    if z >= 0:
        return 1/(1+math.exp(-z))
    e = math.exp(z)
    return e/(1+e)


def fit_linear(xs, ys, logistic=False, penalty=.1, epochs=400, lr=.05):
    """Batch gradient descent; L2 on weights, never on intercept."""
    w = [0.0]*len(xs[0])
    n = len(ys)
    for _ in range(epochs):
        gradient = [0.0]*len(w)
        for x,y in zip(xs,ys):
            z = dot(x,w)
            err = (sigmoid(z) if logistic else z) - y
            for j,v in enumerate(x):
                gradient[j] += err*v/n
        for j in range(len(w)):
            w[j] -= lr*(gradient[j] + (penalty*w[j] if j else 0))
    return w


def folds(rows, minimum=160, block=20):
    if minimum < 30 or block < 1:
        raise ValueError('Minimum training size >=30 and block >=1')
    if any(a.as_of >= b.as_of for a,b in zip(rows,rows[1:])) or any(r.label_date <= r.as_of for r in rows):
        raise ValueError('Examples must be chronological with forward labels')
    first = next((i for i,r in enumerate(rows) if sum(x.label_date < r.as_of for x in rows[:i]) >= minimum), None)
    if first is None:
        raise ValueError('Not enough eligible training rows; use a longer history')
    for i in range(first,len(rows),block):
        test = rows[i:i+block]
        train = [r for r in rows[:i] if r.label_date < test[0].as_of]
        yield train,test


def evaluate(rows, minimum=160, block=20, use_xgboost=False):
    if use_xgboost:
        from xgboost import XGBRegressor
    predictions, audit = [], []
    for number,(train,test) in enumerate(folds(rows,minimum,block),1):
        scaler = scale_fit([r.x for r in train])
        xs = [transform(r.x,scaler) for r in train]
        ys = [r.y for r in train]
        labels = [int(y>0) for y in ys]
        model = fit_linear(xs,ys)
        classifier = fit_linear(xs,labels,logistic=True)
        if use_xgboost:
            boosted = XGBRegressor(n_estimators=100,max_depth=2,learning_rate=.05,
                                   objective='reg:squarederror',random_state=42,n_jobs=1)
            boosted.fit([list(x[1:]) for x in xs],ys)
        audit.append({'fold':number,'train_rows':len(train),'test_rows':len(test),
                      'last_train_label':train[-1].label_date,'first_test_as_of':test[0].as_of,
                      'last_test_label':test[-1].label_date})
        for r in test:
            x = transform(r.x,scaler)
            p = {'fold':number,'as_of':r.as_of,'label_date':r.label_date,'actual':r.y,
                 'zero_forecast':0.0,'historical_mean':mean(ys),'ridge':dot(x,model),
                 'prior_probability':mean(labels),'logistic_probability':sigmoid(dot(x,classifier))}
            if use_xgboost:
                p['xgboost'] = float(boosted.predict([list(x[1:])])[0])
            predictions.append(p)
    return predictions,audit


def metrics(predictions):
    y = [r['actual'] for r in predictions]
    zero_sse = sum(v*v for v in y)
    regression = {}
    for key in ('zero_forecast','historical_mean','ridge','xgboost'):
        if key not in predictions[0]:
            continue
        errors = [r[key]-r['actual'] for r in predictions]
        sse = sum(e*e for e in errors)
        regression[key] = {'rmse':math.sqrt(sse/len(y)), 'mae':mean(abs(e) for e in errors),
                           'r2_vs_zero':1-sse/zero_sse if zero_sse else None}
    classification = {}
    labels = [int(v>0) for v in y]
    for key in ('prior_probability','logistic_probability'):
        probs = [r[key] for r in predictions]
        clipped = [min(1-1e-12,max(1e-12,p)) for p in probs]
        classification[key] = {'accuracy':mean(int((p>=.5)==bool(a)) for p,a in zip(probs,labels)),
                               'brier':mean((p-a)**2 for p,a in zip(probs,labels)),
                               'log_loss':-mean(a*math.log(p)+(1-a)*math.log(1-p) for p,a in zip(clipped,labels))}
    return {'regression':regression,'classification':classification,'positive_fraction':mean(labels)}


def main():
    parser = argparse.ArgumentParser(description='Expanding-window FX forecasts; educational, not trades')
    parser.add_argument('--csv', type=Path)
    parser.add_argument('--minimum', type=int,default=160)
    parser.add_argument('--block',type=int,default=20)
    parser.add_argument('--xgboost',action='store_true',help='Optional dependency: pip install xgboost')
    parser.add_argument('--out',type=Path,default=Path('reports/ml'))
    args = parser.parse_args()
    path = args.csv or SAMPLE
    records, quality = align_returns(read_series(path,ASSETS))
    rows = examples(records)
    pred,audit = evaluate(rows,args.minimum,args.block,args.xgboost)
    summary = {'source':'user_supplied_unverified' if args.csv else 'federal_reserve_h10_fixed_2000_2001_excerpt',
               'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'quality':quality,
               'features':FEATURES,'eligible_examples':len(rows),'forecasts':len(pred),
               'minimum_train':args.minimum,'block_size':args.block,'folds':audit,
               'xgboost_enabled':args.xgboost,**metrics(pred),
               'limitations':['Historical quote timestamps/publication lag not verified point-in-time',
                              'Descriptive retrospective forecast study, not an executable trading strategy',
                              'Fixed parameters, no hyperparameter tuning or untouched external holdout',
                              'Two currencies, two old years; regime/generalization not established']}
    args.out.mkdir(parents=True,exist_ok=True)
    with (args.out/'predictions.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(pred[0])); w.writeheader(); w.writerows(pred)
    (args.out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    main()
