"""Event-driven simulated execution against a price-time priority order book."""
import argparse
from collections import deque
from dataclasses import dataclass
import heapq
import json
from pathlib import Path
import random
from .microstructure import Book, Event, write_csv

SCALE = 10000  # Tick-basis-point units; integer accounting including fractional fees.
ORDER_HEADER = ("scenario","id","observed_ms","decision_ms","arrival_ms","side","requested","filled","unfilled","observed_mid_ticks","arrival_mid_ticks","vwap_ticks","slippage_ticks_per_unit","fee_ticks")
FILL_HEADER = ("scenario","time_ms","order_id","maker_id","side","price_ticks","quantity","fee_ticks","slippage_ticks")
PATH_HEADER = ("scenario","time_ms","mid_ticks","mark_age_ms","inventory","cash_ticks","realized_pnl_ticks","unrealized_pnl_ticks","equity_pnl_ticks")
OBS_HEADER = ("scenario","observed_ms","decision_ms","observed_mid_ticks","signal","inventory","pending","action")


@dataclass(frozen=True)
class Settings:
    steps: int = 400
    seed: int = 42
    feed_delay_ms: int = 1
    order_delay_ms: int = 2
    fee_bps: int = 2
    max_inventory: int = 20
    observation_interval: int = 5

    def __post_init__(self):
        checks = ((self.steps,20,20000),(self.seed,0,2**31-1),(self.feed_delay_ms,0,100),
                  (self.order_delay_ms,0,100),(self.fee_bps,0,100),(self.max_inventory,1,100),
                  (self.observation_interval,1,100))
        if any(type(n) is not int or not lo<=n<=hi for n,lo,hi in checks):
            raise ValueError("Settings outside supported integer ranges")


class Ledger:
    """Long-only FIFO lot accounting. All internal monetary amounts are scaled ticks."""
    def __init__(self, fee_bps):
        self.fee_bps=fee_bps
        self.inventory=0
        self.cash=0
        self.realized=0
        self.fees=0
        self.lots=deque()

    def fill(self,side,px,qty):
        if side not in ("B","S") or px<=0 or qty<=0 or (side=="S" and qty>self.inventory):
            raise ValueError("invalid ledger fill")
        fee_unit=px*self.fee_bps
        fee=fee_unit*qty
        self.fees+=fee
        if side=="B":
            cost=px*SCALE+fee_unit
            self.cash-=cost*qty
            self.inventory+=qty
            self.lots.append((qty,cost))
        else:
            proceeds=px*SCALE-fee_unit
            self.cash+=proceeds*qty
            self.inventory-=qty
            remaining=qty
            while remaining:
                lot_qty,cost=self.lots.popleft()
                n=min(remaining,lot_qty)
                self.realized+=(proceeds-cost)*n
                remaining-=n
                if n<lot_qty:self.lots.appendleft((lot_qty-n,cost))
        return fee/SCALE

    def mark(self,mid2):
        # mid2 is twice the quoted midpoint, allowing half-tick marks.
        value=mid2*(SCALE//2)
        unrealized=sum(q*(value-cost) for q,cost in self.lots)
        equity=self.cash+self.inventory*value
        if equity!=self.realized+unrealized:raise AssertionError("ledger reconciliation")
        return self.realized/SCALE,unrealized/SCALE,equity/SCALE


def tape(settings):
    """Exogenous quote-refresh and noise-order instructions, common across scenarios."""
    rng=random.Random(settings.seed)
    center=10000
    for _ in range(settings.steps):
        center+=rng.choice((-3,-2,-1,0,1,2,3))
        half=rng.randint(1,3)
        bids=[(center-half-2*i,rng.randint(3,10)) for i in range(3)]
        asks=[(center+half+2*i,rng.randint(3,10)) for i in range(3)]
        side=rng.choice(("B","S")) if rng.random()<.35 else None
        yield bids,asks,side,rng.randint(1,7)


def simulate(settings,scenario="base"):
    book=Book();ledger=Ledger(settings.fee_bps)
    heap=[];seq=0;quote_ids=[];external_id=0;strategy_id=500_000_000
    pending=False;previous_mid=None;last_mid=None;last_mark_time=None
    orders=[];fills=[];path=[];observations=[]
    def schedule(t,priority,kind,payload=None):
        nonlocal seq
        seq+=1;heapq.heappush(heap,(t,priority,seq,kind,payload))
    def mid2():
        b,a=book.best("B"),book.best("S")
        return b+a if b and a else None
    def refresh_mark(t):
        nonlocal last_mid,last_mark_time
        current=mid2()
        if current is not None:last_mid,last_mark_time=current,t
    for t,quotes in enumerate(tape(settings)):
        schedule(t,0,"market",quotes)
        if t%settings.observation_interval==0:schedule(t,2,"capture")
        schedule(t,4,"mark")
    while heap:
        t,_,_,kind,payload=heapq.heappop(heap)
        if kind=="market":
            for oid in quote_ids:
                if oid in book.active:book.process(Event("CANCEL",oid,"-",0,0))
            quote_ids=[]
            bids,asks,noise_side,noise_qty=payload
            for side,levels in (("B",bids),("S",asks)):
                for px,qty in levels:
                    external_id+=1
                    book.process(Event("ADD",external_id,side,px,qty))
                    quote_ids.append(external_id)
            if noise_side:
                external_id+=1
                book.process(Event("MARKET",external_id,noise_side,0,noise_qty))
            refresh_mark(t)
        elif kind=="capture":
            snapshot=mid2()
            if snapshot is not None and t+settings.feed_delay_ms<settings.steps:
                schedule(t+settings.feed_delay_ms,3,"decision",(t,snapshot))
        elif kind=="decision":
            observed,snapshot=payload
            prior=previous_mid;previous_mid=snapshot
            signal=0 if prior is None else (snapshot>prior)-(snapshot<prior)
            action="no_signal"
            was_pending=int(pending)
            if pending:action="pending"
            elif t+settings.order_delay_ms>=settings.steps:action="end_of_horizon"
            elif signal:
                target=settings.max_inventory if signal>0 else 0
                qty=abs(target-ledger.inventory)
                if qty:
                    side="B" if target>ledger.inventory else "S"
                    strategy_id+=1
                    pending=True;action=side
                    schedule(t+settings.order_delay_ms,1,"arrival",(strategy_id,observed,t,snapshot,side,qty))
                else:action="at_target"
            observations.append((scenario,observed,t,snapshot/2,signal,ledger.inventory,was_pending,action))
        elif kind=="arrival":
            oid,observed,decision,snapshot,side,qty=payload
            arrival_mid=mid2()
            trades,state=book.process(Event("MARKET",oid,side,0,qty))
            filled=state[3];unfilled=state[4];notional=0;fees=0;slip=0
            for _,_,maker,px,amount in trades:
                fee=ledger.fill(side,px,amount)
                adverse2=(2*px-snapshot)*(1 if side=="B" else -1)
                notional+=px*amount;fees+=fee;slip+=adverse2*amount
                fills.append((scenario,t,oid,maker,side,px,amount,fee,adverse2*amount/2))
            orders.append((scenario,oid,observed,decision,t,side,qty,filled,unfilled,snapshot/2,
                           None if arrival_mid is None else arrival_mid/2,
                           notional/filled if filled else None,slip/(2*filled) if filled else None,fees))
            pending=False
            if not 0<=ledger.inventory<=settings.max_inventory:raise AssertionError("inventory cap exceeded")
            refresh_mark(t)
        elif kind=="mark":
            refresh_mark(t)
            if last_mid is None:raise AssertionError("no mark available")
            realized,unrealized,equity=ledger.mark(last_mid)
            path.append((scenario,t,last_mid/2,t-last_mark_time,ledger.inventory,ledger.cash/SCALE,realized,unrealized,equity))
    requested=sum(r[6] for r in orders);filled=sum(r[7] for r in orders)
    last=path[-1]
    # Decompose adverse price movement before arrival versus consuming liquidity at arrival.
    comparable=[r for r in orders if r[7] and r[10] is not None]
    comparable_qty=sum(r[7] for r in comparable)
    movement=sum((r[10]-r[9])*(1 if r[5]=="B" else -1)*r[7] for r in comparable)
    liquidity=sum((r[11]-r[10])*(1 if r[5]=="B" else -1)*r[7] for r in comparable)
    summary={"scenario":scenario,"seed":settings.seed,"steps":settings.steps,"feed_delay_ms":settings.feed_delay_ms,
             "order_delay_ms":settings.order_delay_ms,"fee_bps":settings.fee_bps,"max_inventory":settings.max_inventory,
             "observation_interval_ms":settings.observation_interval,"orders":len(orders),"fill_records":len(fills),
             "requested_units":requested,"filled_units":filled,"fill_ratio":filled/requested if requested else None,
             "mean_signed_slippage_ticks":sum(r[-1] for r in fills)/filled if filled else None,
             "slippage_decomposition_units":comparable_qty,
             "mean_latency_movement_ticks":movement/comparable_qty if comparable_qty else None,
             "mean_liquidity_cost_ticks":liquidity/comparable_qty if comparable_qty else None,
             "total_fees_ticks":ledger.fees/SCALE,"final_inventory":last[4],"realized_pnl_ticks":last[6],
             "unrealized_pnl_ticks":last[7],"equity_pnl_ticks":last[8],"max_inventory_observed":max(r[4] for r in path),
             "max_mark_age_ms":max(r[3] for r in path),
             "mean_observation_to_arrival_ms":sum(r[4]-r[2] for r in orders)/len(orders) if orders else None}
    return summary,orders,fills,path,observations


def research(settings,out,delays=(0,2,5)):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    from dataclasses import replace
    summaries=[];all_orders=[];all_fills=[];all_paths=[];all_obs=[]
    for d in delays:
        s,o,f,p,a=simulate(replace(settings,order_delay_ms=d),f"delay_{d}ms")
        summaries.append(s);all_orders.extend(o);all_fills.extend(f);all_paths.extend(p);all_obs.extend(a)
    for name,header,rows in (("orders.csv",ORDER_HEADER,all_orders),("fills.csv",FILL_HEADER,all_fills),
                             ("equity.csv",PATH_HEADER,all_paths),("observations.csv",OBS_HEADER,all_obs)):
        write_csv(out/name,header,rows)
    # Store the same exogenous instructions used in every scenario for audit/replay.
    write_csv(out/"market_tape.csv",("time_ms","side","price_ticks","quantity","event"),
              ((t,side,px,qty,"QUOTE") for t,(bids,asks,_,_) in enumerate(tape(settings))
               for side,levels in (("B",bids),("S",asks)) for px,qty in levels))
    write_csv(out/"noise_orders.csv",("time_ms","side","quantity"),
              ((t,side,qty) for t,(_,_,side,qty) in enumerate(tape(settings)) if side))
    result={"scenarios":summaries,"assumptions":"Synthetic exogenous quote refresh; long-only one-pending-order momentum rule; IOC market orders; fixed virtual delays and per-fill fees; FIFO lots; open inventory marked, not liquidated. Identical exogenous instructions, not identical submitted orders; no market prediction claim."}
    (out/"summary.json").write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf-8")
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=Path("reports/execution"))
    p.add_argument("--steps",type=int,default=400);p.add_argument("--seed",type=int,default=42)
    p.add_argument("--feed-delay-ms",type=int,default=1);p.add_argument("--fee-bps",type=int,default=2)
    p.add_argument("--max-inventory",type=int,default=20)
    p.add_argument("--delays",type=int,nargs="+",default=[0,2,5])
    args=p.parse_args()
    try:
        if len(args.delays)>10 or len(set(args.delays))!=len(args.delays):raise ValueError("use 1-10 distinct delays")
        settings=Settings(steps=args.steps,seed=args.seed,feed_delay_ms=args.feed_delay_ms,fee_bps=args.fee_bps,max_inventory=args.max_inventory)
        print(json.dumps(research(settings,args.out,args.delays),indent=2))
    except ValueError as exc:p.error(str(exc))


if __name__=="__main__":main()
