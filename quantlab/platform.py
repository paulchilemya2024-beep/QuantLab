"""Local research workbench: persisted experiments, reproducible pipelines and HTTP API."""
import argparse
from contextlib import contextmanager
import csv
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import threading
import uuid
from . import __version__

PROJECT = Path(__file__).resolve().parents[1]
WEB = Path(__file__).resolve().parent / 'web'
STAGES = {'backtest':'quantlab','statistics':'quantlab.research','ml':'quantlab.ml',
          'portfolio':'quantlab.portfolio','robustness':'quantlab.robustness','derivatives':'quantlab.derivatives','microstructure':'quantlab.microstructure','execution':'quantlab.execution'}
PROFILES = {'full':tuple(STAGES), 'portfolio':('portfolio',), 'ml':('ml',), 'robustness':('robustness',), 'derivatives':('derivatives',), 'microstructure':('microstructure',), 'execution':('execution',)}
ID = re.compile(r'^[0-9a-f]{32}$')


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(config):
    if not isinstance(config,dict) or set(config)-{'profile','cost_bps','gamma'}:
        raise ValueError('Only profile, cost_bps and gamma are accepted')
    profile=config.get('profile','full')
    if not isinstance(profile,str) or profile not in PROFILES:
        raise ValueError('Unknown experiment profile')
    cost,gamma=config.get('cost_bps',10),config.get('gamma',5)
    if (type(cost) not in (int,float) or type(gamma) not in (int,float)
            or not math.isfinite(cost) or not math.isfinite(gamma) or not 0<=cost<=100 or not .1<=gamma<=50):
        raise ValueError('Cost must be 0–100 bps and gamma 0.1–50')
    if profile!='portfolio' and (cost!=10 or gamma!=5):
        raise ValueError('Only the portfolio profile supports explicit parameter changes')
    return {'profile':profile,'cost_bps':cost,'gamma':gamma}


def fingerprint():
    paths=sorted([*PROJECT.glob('quantlab/*.py'),*PROJECT.glob('quantlab/web/*'),*PROJECT.glob('examples/*.csv')])
    return {p.relative_to(PROJECT).as_posix():sha(p) for p in paths if p.is_file()}


class Store:
    def __init__(self,root):
        self.root=Path(root).resolve(); self.root.mkdir(parents=True,exist_ok=True)
        self.db=self.root/'experiments.sqlite3'
        with self.connect() as c:
            c.execute('''CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, created TEXT NOT NULL,
                       finished TEXT, status TEXT NOT NULL, stage TEXT, config TEXT NOT NULL,
                       version TEXT NOT NULL, error TEXT)''')

    @contextmanager
    def connect(self):
        c=sqlite3.connect(self.db,timeout=10); c.row_factory=sqlite3.Row
        try:
            with c: yield c
        finally: c.close()

    def create(self,config):
        config=validate(config); rid=uuid.uuid4().hex
        (self.root/rid).mkdir()
        with self.connect() as c:
            c.execute('INSERT INTO runs VALUES (?,?,?,?,?,?,?,?)',(rid,now(),None,'queued',None,json.dumps(config),__version__,None))
        return rid

    def get(self,rid):
        if not ID.fullmatch(rid): return None
        with self.connect() as c:
            r=c.execute('SELECT * FROM runs WHERE id=?',(rid,)).fetchone()
        return self.decode(r) if r else None

    @staticmethod
    def decode(r):
        d=dict(r); d['config']=json.loads(d['config']); return d

    def list(self):
        with self.connect() as c:
            return [self.decode(r) for r in c.execute('SELECT * FROM runs ORDER BY created DESC, rowid DESC LIMIT 100')]

    def claim(self,rid):
        with self.connect() as c:
            return c.execute("UPDATE runs SET status='running' WHERE id=? AND status='queued'",(rid,)).rowcount==1

    def update(self,rid,status,stage=None,error=None):
        with self.connect() as c:
            c.execute('UPDATE runs SET status=?,stage=?,finished=?,error=? WHERE id=?',
                      (status,stage,now() if status in ('succeeded','failed') else None,error,rid))

    def execute(self,rid):
        row=self.get(rid)
        if not row or not self.claim(rid): raise ValueError('Run does not exist or was already claimed')
        config=row['config']; root=self.root/rid
        current=None
        try:
            code=fingerprint()
            for stage in PROFILES[config['profile']]:
                current=stage; self.update(rid,'running',stage)
                destination=root/stage; destination.mkdir()
                cmd=[sys.executable,'-m',STAGES[stage],'--out',str(destination)]
                if stage=='portfolio':
                    cmd.extend(['--cost-bps',str(config['cost_bps']),'--gamma',str(config['gamma'])])
                with (destination/'execution.log').open('wb') as log:
                    subprocess.run(cmd,cwd=PROJECT,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
                if not (destination/'summary.json').is_file(): raise RuntimeError('Stage did not produce a summary')
            if code!=fingerprint(): raise RuntimeError('Research source files changed during experiment')
            manifest={'schema':2,'id':rid,'version':__version__,'python':sys.version.split()[0], 'config':config,
                      'sources':code,'artifacts':[]}
            for stage in PROFILES[config['profile']]:
                for file in sorted((root/stage).iterdir()):
                    if file.is_file() and file.suffix in ('.json','.csv','.log'):
                        manifest['artifacts'].append({'stage':stage,'file':file.name,'size':file.stat().st_size,'sha256':sha(file)})
            bundle=build_dashboard(root, config['profile'])
            (root/'dashboard.json').write_text(json.dumps(bundle,allow_nan=False),encoding='utf-8')
            manifest['dashboard_sha256']=sha(root/'dashboard.json')
            (root/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
            self.update(rid,'succeeded')
        except Exception as exc:
            # A failed run retains logs and metadata, without pretending its outputs are complete.
            self.update(rid,'failed',current,f'{type(exc).__name__}: {exc}')
        return self.get(rid)

    def detail(self,rid):
        row=self.get(rid)
        if row and row['status']=='succeeded':
            root=self.root/rid
            row['results']=json.loads((root/'dashboard.json').read_text(encoding='utf-8'))
            row['manifest']=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
        return row

    def verify(self,rid):
        """Verify the recorded output set against its manifest, without trusting paths."""
        row=self.get(rid)
        if not row or row['status']!='succeeded':
            return {'ok':False,'id':rid,'errors':['Run is missing or not completed'],'checked':0}
        root=self.root/rid
        errors=[]; checked=0; dashboard_verified=None; source_match=None
        try:
            manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
            schema=manifest.get('schema',1)
            if schema not in (1,2) or manifest.get('id')!=rid or manifest.get('version')!=row['version'] or manifest.get('config')!=row['config']:
                raise ValueError('Manifest identity or schema mismatch')
            source_match=manifest['sources']==fingerprint()
            seen=set()
            for item in manifest['artifacts']:
                stage,name=item['stage'],item['file']
                if stage not in STAGES or not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*\.(csv|json|log)',name):
                    raise ValueError('Invalid manifest artifact path')
                key=(stage,name)
                if key in seen: raise ValueError('Duplicate artifact')
                seen.add(key)
                p=root/stage/name
                if p.is_symlink() or p.parent.is_symlink() or not p.is_file():
                    errors.append(f'Missing or invalid file: {stage}/{name}')
                elif p.stat().st_size!=item['size'] or sha(p)!=item['sha256']:
                    errors.append(f'Hash or size mismatch: {stage}/{name}')
                else: checked+=1
            if schema==2:
                expected=set(PROFILES[row['config']['profile']])
                actual={stage for stage,_ in seen}
                if actual!=expected:errors.append('Stage coverage mismatch')
                for stage in expected:
                    if (stage,'summary.json') not in seen:errors.append(f'Missing summary listing: {stage}')
                    folder=root/stage
                    if folder.is_dir() and not folder.is_symlink():
                        for item in folder.iterdir():
                            if item.suffix in ('.csv','.json','.log') and (stage,item.name) not in seen:
                                errors.append(f'Unexpected artifact: {stage}/{item.name}')
                dashboard=root/'dashboard.json'
                dashboard_verified=dashboard.is_file() and not dashboard.is_symlink() and sha(dashboard)==manifest.get('dashboard_sha256')
                if not dashboard_verified:errors.append('Dashboard hash mismatch')
        except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
            errors.append(f'Invalid manifest: {exc}')
        return {'id':rid,'ok':not errors,'checked':checked,'errors':errors,
                'dashboard_verified':dashboard_verified,'current_sources_match':source_match}

    def artifact(self,rid,stage,name):
        row=self.get(rid)
        if not row or row['status']!='succeeded' or stage not in STAGES or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*\.(csv|json|log)',name):
            return None
        root=self.root/rid
        manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
        item=next((a for a in manifest['artifacts'] if a['stage']==stage and a['file']==name),None)
        if item is None: return None
        path=root/stage/name
        if path.is_symlink() or path.parent.is_symlink() or not path.is_file() or path.stat().st_size!=item['size'] or sha(path)!=item['sha256']: return None
        return path


def csv_rows(path):
    with path.open(newline='',encoding='utf-8-sig') as f: return list(csv.DictReader(f))


def build_dashboard(root,profile):
    summaries={s:json.loads((root/s/'summary.json').read_text(encoding='utf-8')) for s in PROFILES[profile]}
    charts={}
    for stage in ('portfolio','robustness'):
        if stage not in summaries: continue
        series={}
        for r in csv_rows(root/stage/'paths.csv'):
            series.setdefault(r['strategy'],[]).append({'date':r['end'],'equity':float(r['equity'])})
        charts[stage]=series
    if 'ml' in summaries:
        charts['ml']=[{'date':r['label_date'],'fold':int(r['fold']),'actual':float(r['actual']),'ridge':float(r['ridge']),
                       'probability':float(r['logistic_probability'])} for r in csv_rows(root/'ml'/'predictions.csv')]
    if 'portfolio' in summaries:
        charts['frontier']=[{'risk':float(r['volatility_252']),'return':float(r['expected_return_252'])}
                            for r in csv_rows(root/'portfolio'/'efficient_frontier.csv')]
    if 'statistics' in summaries:
        charts['statistics']=[{'date':r['end'],'eur':float(r['EUR_USD_return']),'gbp':float(r['GBP_USD_return'])}
                              for r in csv_rows(root/'statistics'/'aligned_returns.csv')]
    if 'derivatives' in summaries:
        charts['derivatives'] = [
            {k: (v if k=='kind' else float(v)) for k,v in row.items()}
            for row in csv_rows(root/'derivatives'/'spot_sensitivity.csv')]
        charts['derivatives_convergence'] = [
            {k: (v if k in ('kind','method') else float(v) if v else None) for k,v in row.items()}
            for row in csv_rows(root/'derivatives'/'convergence.csv')]
    if 'microstructure' in summaries:
        charts['microstructure'] = [
            {k:(v if k=='event' else int(v) if v else None) for k,v in row.items()}
            for row in csv_rows(root/'microstructure'/'snapshots.csv')]
    if 'execution' in summaries:
        charts['execution'] = [
            {k:(v if k=='scenario' else float(v)) for k,v in row.items()}
            for row in csv_rows(root/'execution'/'equity.csv')]
    return {'summaries':summaries,'charts':charts}


class LocalServer(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,address,store):
        super().__init__(address,Handler)
        self.store=store; self.active=threading.Lock()


class Handler(BaseHTTPRequestHandler):
    server_version='QuantLab/1.0'
    def send_bytes(self,status,data,mime,filename=None):
        self.send_response(status); self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        if filename: self.send_header('Content-Disposition',f'attachment; filename="{filename}"')
        self.end_headers(); self.wfile.write(data)

    def respond(self,status,value):
        self.send_bytes(status,json.dumps(value,allow_nan=False).encode(),'application/json; charset=utf-8')

    def valid_host(self):
        port=self.server.server_port
        return self.headers.get('Host') in (f'127.0.0.1:{port}',f'localhost:{port}')

    def do_GET(self):
        if not self.valid_host(): return self.respond(403,{'error':'Local host required'})
        static={'/':('index.html','text/html; charset=utf-8'),'/styles.css':('styles.css','text/css; charset=utf-8'),
                '/app.js':('app.js','text/javascript; charset=utf-8')}
        if self.path in static:
            name,mime=static[self.path]; return self.send_bytes(200,(WEB/name).read_bytes(),mime)
        if self.path=='/api/health': return self.respond(200,{'status':'ok','version':__version__})
        if self.path=='/api/runs': return self.respond(200,self.server.store.list())
        parts=self.path.split('/')
        if len(parts)==4 and parts[:3]==['','api','runs']:
            row=self.server.store.detail(parts[3]); return self.respond(200 if row else 404,row or {'error':'Run not found'})
        if len(parts)==5 and parts[:3]==['','api','runs'] and parts[4]=='verify':
            result=self.server.store.verify(parts[3]); return self.respond(200 if result['ok'] else 409,result)
        if len(parts)==7 and parts[:3]==['','api','runs'] and parts[4]=='artifact':
            path=self.server.store.artifact(parts[3],parts[5],parts[6])
            if path: return self.send_bytes(200,path.read_bytes(),'application/octet-stream',path.name)
        return self.respond(404,{'error':'Not found'})

    def do_POST(self):
        if not self.valid_host(): return self.respond(403,{'error':'Local host required'})
        origin=self.headers.get('Origin')
        if origin and origin!=f'http://{self.headers.get("Host")}': return self.respond(403,{'error':'Origin rejected'})
        if self.path!='/api/runs': return self.respond(404,{'error':'Not found'})
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=4096 or self.headers.get_content_type()!='application/json': raise ValueError('Expected bounded JSON body')
            config=validate(json.loads(self.rfile.read(length)))
        except (ValueError,UnicodeError) as e: return self.respond(400,{'error':str(e)})
        if not self.server.active.acquire(blocking=False): return self.respond(409,{'error':'Another experiment is running'})
        try:
            rid=self.server.store.create(config)
            def work():
                try: self.server.store.execute(rid)
                finally: self.server.active.release()
            threading.Thread(target=work,daemon=True).start()
        except Exception:
            self.server.active.release(); return self.respond(500,{'error':'Could not create run'})
        return self.respond(202,self.server.store.get(rid))


def main():
    p=argparse.ArgumentParser(description='QuantLab local experiment platform')
    p.add_argument('action',choices=('run','serve','list','verify'))
    p.add_argument('--root',type=Path,default=Path(os.getenv('QUANTLAB_ROOT','reports/platform')))
    p.add_argument('--profile',choices=PROFILES,default='full'); p.add_argument('--cost-bps',type=float,default=10)
    p.add_argument('--gamma',type=float,default=5); p.add_argument('--port',type=int,default=8765)
    p.add_argument('--run-id'); p.add_argument('--bind',choices=('127.0.0.1','0.0.0.0'),default='127.0.0.1')
    args=p.parse_args(); store=Store(args.root)
    if args.action=='list': print(json.dumps(store.list(),indent=2)); return
    if args.action=='verify':
        if not args.run_id: p.error('verify requires --run-id')
        result=store.verify(args.run_id); print(json.dumps(result,indent=2))
        if not result['ok']: raise SystemExit(1)
        return
    if args.action=='run':
        rid=store.create({'profile':args.profile,'cost_bps':args.cost_bps,'gamma':args.gamma})
        result=store.execute(rid); print(json.dumps(result,indent=2))
        if result['status']!='succeeded': raise SystemExit(1)
        return
    with LocalServer((args.bind,args.port),store) as server:
        print(f'QuantLab running at http://127.0.0.1:{server.server_port}',flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass


if __name__=='__main__': main()
