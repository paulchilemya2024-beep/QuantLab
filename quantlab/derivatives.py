"""Vanilla options research: risk-neutral pricing, sensitivities and numerical checks."""
import argparse
import csv
import json
import math
import random
import statistics
from dataclasses import asdict, dataclass, replace
from pathlib import Path


@dataclass(frozen=True)
class Contract:
    spot: float = 100
    strike: float = 100
    maturity: float = 1
    rate: float = .05
    volatility: float = .20
    dividend: float = 0

    def __post_init__(self):
        for name, value in asdict(self).items():
            if type(value) not in (float, int) or not math.isfinite(value):
                raise ValueError(f"{name} must be finite")
        if not (0 < self.spot <= 1e7 and 0 < self.strike <= 1e7
                and 1/3650 <= self.maturity <= 30 and .0001 <= self.volatility <= 5
                and -.25 <= self.rate <= 1 and -.25 <= self.dividend <= 1):
            raise ValueError("Contract outside supported numerical domain")


def normal_cdf(x):
    return .5 * math.erfc(-x / math.sqrt(2))


def normal_pdf(x):
    return math.exp(-x*x/2)/math.sqrt(2*math.pi)


def sign(kind):
    if kind not in ("call", "put"):
        raise ValueError("kind must be call or put")
    return 1 if kind == "call" else -1


def bounds(c, kind):
    n = sign(kind)
    s = c.spot*math.exp(-c.dividend*c.maturity)
    k = c.strike*math.exp(-c.rate*c.maturity)
    return max(0, n*(s-k)), s if n == 1 else k


def black_scholes(c, kind):
    """European price and analytic Greeks. Theta/year, vega and rho per 1 percentage point."""
    n = sign(kind)
    S, K, T, r, sigma, q = c.spot, c.strike, c.maturity, c.rate, c.volatility, c.dividend
    root = math.sqrt(T)
    d1 = (math.log(S/K)+(r-q+sigma*sigma/2)*T)/(sigma*root)
    d2 = d1-sigma*root
    dq, dr = math.exp(-q*T), math.exp(-r*T)
    a, b, density = normal_cdf(n*d1), normal_cdf(n*d2), normal_pdf(d1)
    return {
        "price": max(0., n*(S*dq*a-K*dr*b)),
        "delta": n*dq*a,
        "gamma": dq*density/(S*sigma*root),
        "vega_1pp": S*dq*density*root/100,
        "theta_year": -S*dq*density*sigma/(2*root) + n*q*S*dq*a - n*r*K*dr*b,
        "rho_1pp": n*K*T*dr*b/100,
    }


def implied_volatility(c, kind, observed, tolerance=1e-9):
    """Bisection in supported volatility domain; reject non-unique boundary prices."""
    lo_bound, hi_bound = bounds(c, kind)
    if type(observed) not in (int,float) or not math.isfinite(observed) or not lo_bound < observed < hi_bound:
        raise ValueError("Price must be strictly inside European no-arbitrage bounds")
    low, high = .0001, 5.
    low_price = black_scholes(replace(c, volatility=low), kind)["price"]
    high_price = black_scholes(replace(c, volatility=high), kind)["price"]
    if not low_price < observed < high_price:
        raise ValueError("Price has no identifiable solution inside supported volatility domain")
    for _ in range(100):
        mid = (low+high)/2
        value = black_scholes(replace(c, volatility=mid), kind)["price"]
        if abs(value-observed) < tolerance or high-low < 1e-10:
            return mid
        if value < observed:
            low = mid
        else:
            high = mid
    raise RuntimeError("Implied volatility did not converge")


def binomial(c, kind, steps=400, american=False):
    """Cox-Ross-Rubinstein recombining tree; O(steps^2) time, O(steps) memory."""
    if type(steps) is not int or not 1 <= steps <= 3000:
        raise ValueError("steps must be an integer from 1 to 3000")
    n = sign(kind)
    dt = c.maturity/steps
    up = math.exp(c.volatility*math.sqrt(dt))
    down = 1/up
    p = (math.exp((c.rate-c.dividend)*dt)-down)/(up-down)
    if not 0 <= p <= 1:
        raise ValueError("CRR probability invalid; increase steps or adjust contract")
    discount = math.exp(-c.rate*dt)
    if steps*math.log(up) > 650:
        raise ValueError('Tree exceeds safe floating-point exponent range')
    values = [max(n*(c.spot*math.exp((2*j-steps)*math.log(up))-c.strike),0)
              for j in range(steps+1)]
    for level in range(steps-1,-1,-1):
        for j in range(level+1):
            continuation = discount*((1-p)*values[j]+p*values[j+1])
            if american:
                exercise = max(n*(c.spot*math.exp((2*j-level)*math.log(up))-c.strike),0)
                continuation = max(continuation, exercise)
            values[j] = continuation
    return values[0]


def monte_carlo(c, kind, pairs=20000, seed=42):
    """Exact GBM terminal draw, antithetic pairs; uncertainty computed on pair means."""
    if type(pairs) is not int or not 2 <= pairs <= 200000:
        raise ValueError("pairs must be an integer between 2 and 200000")
    n = sign(kind)
    rng = random.Random(seed)
    drift = (c.rate-c.dividend-c.volatility**2/2)*c.maturity
    diffusion = c.volatility*math.sqrt(c.maturity)
    discount = math.exp(-c.rate*c.maturity)
    means = []
    for _ in range(pairs):
        z = rng.gauss(0,1)
        a = max(n*(c.spot*math.exp(drift+diffusion*z)-c.strike),0)
        b = max(n*(c.spot*math.exp(drift-diffusion*z)-c.strike),0)
        means.append(discount*(a+b)/2)
    estimate = statistics.fmean(means)
    se = statistics.stdev(means)/math.sqrt(pairs)
    return {"price":estimate,"standard_error":se,"ci95_low":estimate-1.96*se,
            "ci95_high":estimate+1.96*se,"pairs":pairs,"paths":pairs*2,"seed":seed}


def research(c, out):
    out = Path(out)
    out.mkdir(parents=True,exist_ok=True)
    models = {}
    convergence = []
    for kind in ("call","put"):
        bs = black_scholes(c,kind)
        mc = monte_carlo(c,kind)
        models[kind] = {"black_scholes":bs,"monte_carlo":mc,
                        "european_tree":binomial(c,kind),"american_tree":binomial(c,kind,american=True),
                        "bounds":bounds(c,kind)}
        try:
            models[kind]["synthetic_iv"] = implied_volatility(c,kind,bs["price"])
        except ValueError:
            models[kind]["synthetic_iv"] = None
        for steps in (50,100,200,400,800):
            value = binomial(c,kind,steps)
            convergence.append({"kind":kind,"method":"CRR","samples":steps,"price":value,
                                "absolute_error":abs(value-bs["price"]),"standard_error":""})
        for pairs in (250,1000,5000,20000):
            result = monte_carlo(c,kind,pairs)
            convergence.append({"kind":kind,"method":"MC","samples":pairs*2,"price":result["price"],
                                "absolute_error":abs(result["price"]-bs["price"]),"standard_error":result["standard_error"]})
    scenarios = []
    for i in range(21):
        spot = min(1e7,c.spot*(.5+i*.05))
        changed = replace(c,spot=spot)
        for kind in ("call","put"):
            scenarios.append({"spot":spot,"kind":kind,**black_scholes(changed,kind)})
    for name, rows in (("convergence.csv",convergence),("spot_sensitivity.csv",scenarios)):
        with (out/name).open("w",newline="",encoding="utf-8") as f:
            writer = csv.DictWriter(f,fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    parity = (models["call"]["black_scholes"]["price"]-models["put"]["black_scholes"]["price"]
              - c.spot*math.exp(-c.dividend*c.maturity)+c.strike*math.exp(-c.rate*c.maturity))
    summary = {"contract":asdict(c),"models":models,"put_call_parity_residual":parity,
               "assumptions":"Hypothetical vanilla contracts; constant volatility/rates/dividends; no observed option market quotes."}
    (out/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False),encoding="utf-8")
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=Path("reports/derivatives"))
    for name,value in asdict(Contract()).items():
        p.add_argument("--"+name,type=float,default=value)
    args = vars(p.parse_args())
    out = args.pop("out")
    try:
        summary = research(Contract(**args),out)
    except ValueError as exc:
        p.error(str(exc))
    print(json.dumps(summary,indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
