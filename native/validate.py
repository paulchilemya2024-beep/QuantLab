"""Compile C++17 engine and verify exact replay output against Python reference."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from quantlab.microstructure import fixture, replay


def validate(engine,out,count=10000):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    runs=[]
    for seed in (42,7,99):
        directory=out/f"seed_{seed}"
        summary=replay(fixture(count,seed),directory)
        fills=directory/"native_fills.csv"
        snaps=directory/"native_snapshots.csv"
        subprocess.run([str(engine),str(directory/"events.csv"),str(fills),str(snaps)],check=True)
        for original,native in ((directory/"fills.csv",fills),(directory/"snapshots.csv",snaps)):
            if original.read_text()!=native.read_text(): raise AssertionError(f"Replay mismatch: {native}")
        runs.append({"seed":seed,**summary})
    bench=json.loads(subprocess.check_output([str(engine),str(out/"seed_42"/"events.csv"),"--bench","100"],text=True))
    if bench["matched_quantity_checksum"]!=100*runs[0]["matched_quantity"]:
        raise AssertionError("benchmark checksum mismatch")
    result={"parity":"exact match for every fill and snapshot","replays":runs,"benchmark":bench,
            "benchmark_scope":"Single-threaded in-memory replay including book construction and per-event fills/snapshot creation; excludes CSV parsing/writing; synthetic workload."}
    (out/"validation.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=Path("reports/native_validation"))
    p.add_argument("--compiler",default="g++")
    p.add_argument("--count",type=int,default=10000)
    args=p.parse_args()
    if not 1<=args.count<=100000:p.error("count must be 1..100000")
    with TemporaryDirectory() as d:
        engine=Path(d)/("orderbook.exe" if sys.platform=="win32" else "orderbook")
        source=Path(__file__).resolve().parent/"orderbook.cpp"
        subprocess.run([args.compiler,"-std=c++17","-O3","-Wall","-Wextra","-Wpedantic",str(source),"-o",str(engine)],check=True)
        print(json.dumps(validate(engine,args.out,args.count),indent=2))


if __name__=="__main__":main()
