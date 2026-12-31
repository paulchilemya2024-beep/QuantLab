"""Deterministic price-time priority reference engine and synthetic replay reports."""
import argparse
from collections import OrderedDict
import csv
from dataclasses import dataclass
import json
from pathlib import Path
import random
import re

MAX = 1_000_000_000
HEADER = ("event","id","side","price_ticks","quantity")
FILL_HEADER = ("event_index","taker_id","maker_id","price_ticks","quantity")
SNAPSHOT_HEADER = ("event_index","event","id","filled","unfilled","rested","bid_ticks","bid_qty","ask_ticks","ask_qty","spread_ticks")


@dataclass(frozen=True)
class Event:
    event: str
    id: int
    side: str
    price_ticks: int
    quantity: int

    def __post_init__(self):
        if self.event not in ("ADD","MARKET","CANCEL"):
            raise ValueError("unknown event")
        if any(type(x) is not int or not 0<=x<=MAX for x in (self.id,self.price_ticks,self.quantity)) or self.id==0:
            raise ValueError("invalid integer field")
        if self.event=="CANCEL":
            if (self.side,self.price_ticks,self.quantity)!=("-",0,0):
                raise ValueError("cancel requires side -, price 0, quantity 0")
        elif self.side not in ("B","S") or self.quantity==0 or (self.event=="ADD")!=(self.price_ticks>0):
            raise ValueError("invalid order fields")


class Book:
    def __init__(self):
        self.levels={"B":{},"S":{}}
        self.totals={"B":{},"S":{}}
        self.active={}
        self.seen=set()
        self.index=0

    def best(self,side):
        levels=self.levels[side]
        return (max(levels) if side=="B" else min(levels)) if levels else 0

    def remove(self,oid):
        side,px=self.active.pop(oid)
        level=self.levels[side][px]
        qty=level.pop(oid)
        self.totals[side][px]-=qty
        if not level:
            del self.levels[side][px]
            del self.totals[side][px]
        return qty

    def process(self,e):
        if e.event=="CANCEL":
            if e.id not in self.active: raise ValueError("cancel requires active order")
        elif e.id in self.seen:
            raise ValueError("duplicate order ID")
        self.index+=1
        fills=[]
        filled=rested=unfilled=0
        if e.event=="CANCEL":
            unfilled=self.remove(e.id)
        else:
            self.seen.add(e.id)
            rem=e.quantity
            opposite="S" if e.side=="B" else "B"
            while rem:
                px=self.best(opposite)
                if not px or (e.event=="ADD" and (px>e.price_ticks if e.side=="B" else px<e.price_ticks)): break
                level=self.levels[opposite][px]
                maker,qty=next(iter(level.items()))
                amount=min(rem,qty)
                fills.append((self.index,e.id,maker,px,amount))
                rem-=amount
                filled+=amount
                if amount==qty: self.remove(maker)
                else:
                    level[maker]-=amount
                    self.totals[opposite][px]-=amount
            if rem and e.event=="ADD":
                self.levels[e.side].setdefault(e.price_ticks,OrderedDict())[e.id]=rem
                self.totals[e.side][e.price_ticks]=self.totals[e.side].get(e.price_ticks,0)+rem
                self.active[e.id]=(e.side,e.price_ticks)
                rested=rem
            else: unfilled=rem
        b,a=self.best("B"),self.best("S")
        snap=(self.index,e.event,e.id,filled,unfilled,rested,b,self.totals["B"].get(b,0),
              a,self.totals["S"].get(a,0),a-b if b and a else "")
        return fills,snap


def read_events(path):
    with Path(path).open(newline="",encoding="utf-8") as f:
        reader=csv.reader(f)
        if tuple(next(reader,[]))!=HEADER: raise ValueError("invalid event header")
        for row in reader:
            if len(row)!=5 or any(not re.fullmatch(r"[0-9]{1,10}",row[i]) for i in (1,3,4)):
                raise ValueError("invalid event row")
            yield Event(row[0],int(row[1]),row[2],int(row[3]),int(row[4]))


def write_csv(path,header,rows):
    with Path(path).open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f,lineterminator="\n"); w.writerow(header); w.writerows(rows)


def fixture(count=2000,seed=42):
    """Generate reproducible artificial orders with valid cancellations."""
    rng=random.Random(seed); book=Book(); events=[]
    for i in range(1,count+1):
        if book.active and rng.random()<.18:
            e=Event("CANCEL",rng.choice(sorted(book.active)),"-",0,0)
        else:
            side=rng.choice(("B","S")); market=rng.random()<.18
            e=Event("MARKET" if market else "ADD",i,side,0 if market else rng.randint(9950,10050),rng.randint(1,30))
        events.append(e);book.process(e)
    return events


def replay(events,out):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    book=Book(); fills=[]; snaps=[]; rows=[]
    for e in events:
        f,s=book.process(e);fills.extend(f);snaps.append(s)
        rows.append((e.event,e.id,e.side,e.price_ticks,e.quantity))
    write_csv(out/"events.csv",HEADER,rows)
    write_csv(out/"fills.csv",FILL_HEADER,fills)
    write_csv(out/"snapshots.csv",SNAPSHOT_HEADER,snaps)
    spreads=[s[-1] for s in snaps if s[-1]!=""]
    summary={"events":len(rows),"fills":len(fills),"matched_quantity":sum(f[4] for f in fills),
             "mean_spread_ticks":sum(spreads)/len(spreads) if spreads else None,
             "two_sided_snapshots":len(spreads),"active_orders":len(book.active),
             "market_unfilled_quantity":sum(s[4] for s in snaps if s[1]=="MARKET"),
             "assumptions":"Synthetic single-instrument, price-time priority, integer ticks; no fees, latencies, hidden liquidity or live market data."}
    (out/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=Path("reports/microstructure"))
    p.add_argument("--csv",type=Path)
    p.add_argument("--count",type=int,default=2000)
    p.add_argument("--seed",type=int,default=42)
    args=p.parse_args()
    if not 1<=args.count<=100000:p.error("count must be 1..100000")
    try: print(json.dumps(replay(read_events(args.csv) if args.csv else fixture(args.count,args.seed),args.out),indent=2))
    except ValueError as e:p.error(str(e))


if __name__=="__main__":main()
