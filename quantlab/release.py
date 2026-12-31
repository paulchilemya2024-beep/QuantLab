"""End-to-end research release validation: HTTP launch, integrity, deterministic repeat."""
import argparse
import hashlib
import json
from pathlib import Path
import threading
import time
from urllib.request import Request, build_opener, ProxyHandler
from .platform import Store, LocalServer, PROFILES


def validate_release(root,profile="full",timeout=300):
    root=Path(root)
    store=Store(root)
    started=time.perf_counter()
    opener=build_opener(ProxyHandler({}))
    with LocalServer(("127.0.0.1",0),store) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base=f"http://127.0.0.1:{server.server_port}"
        def get(path):
            with opener.open(base+path,timeout=10) as response:return json.load(response)
        try:
            with opener.open(Request(base+"/api/runs",data=json.dumps({"profile":profile}).encode(),
                                     headers={"Content-Type":"application/json","Origin":base}),timeout=10) as response:
                if response.status!=202:raise AssertionError("Expected asynchronous 202")
                rid=json.load(response)["id"]
            deadline=time.monotonic()+timeout
            while True:
                run=get("/api/runs/"+rid)
                if run["status"] in ("failed","succeeded"):break
                if time.monotonic()>deadline:raise TimeoutError("Research run timed out")
                time.sleep(.4)
            if run["status"]!="succeeded":raise AssertionError(run["error"])
            manifest=run["manifest"]
            verify=get(f"/api/runs/{rid}/verify")
            if not verify["ok"] or not verify["dashboard_verified"] or not verify["current_sources_match"]:
                raise AssertionError(verify)
            for item in manifest["artifacts"]:
                with opener.open(base+f"/api/runs/{rid}/artifact/{item['stage']}/{item['file']}",timeout=10) as response:
                    blob=response.read()
                if len(blob)!=item["size"] or hashlib.sha256(blob).hexdigest()!=item["sha256"]:
                    raise AssertionError("Artifact download mismatch")
            if set(run["results"]["summaries"])!=set(PROFILES[profile]):raise AssertionError("Stage coverage mismatch")
        finally:
            server.shutdown();thread.join(timeout=5)
    second=store.create({"profile":profile})
    result=store.execute(second)
    if result["status"]!="succeeded":raise AssertionError(result["error"])
    other=Store(root).detail(second)
    integrity=store.verify(second)
    if not integrity["ok"] or not integrity["dashboard_verified"] or not integrity["current_sources_match"]:
        raise AssertionError(integrity)
    def hashes(m):
        return {(a["stage"],a["file"]):a["sha256"] for a in m["artifacts"] if not a["file"].endswith(".log")}
    a,b=hashes(manifest),hashes(other["manifest"])
    differences=[f"{s}/{f}" for s,f in sorted(set(a)|set(b)) if a.get((s,f))!=b.get((s,f))]
    if differences or manifest["dashboard_sha256"]!=other["manifest"]["dashboard_sha256"]:
        raise AssertionError(f"Determinism mismatch: {differences}")
    report={"profile":profile,"stages":list(PROFILES[profile]),"api_run_id":rid,"repeat_run_id":second,
            "http_artifacts_verified":len(manifest["artifacts"]),"repeat_data_artifacts_identical":len(a),
            "dashboard_identical":True,"source_fingerprints_identical":manifest["sources"]==other["manifest"]["sources"],
            "elapsed_seconds":round(time.perf_counter()-started,3),
            "scope":"Same source, Python runtime and parameters; JSON/CSV byte hashes compared; execution logs verified but excluded from repeat comparison."}
    (root/"release_validation.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("reports/release_validation"))
    p.add_argument("--profile",choices=PROFILES,default="full")
    args=p.parse_args()
    print(json.dumps(validate_release(args.root,args.profile),indent=2))


if __name__=="__main__":main()
