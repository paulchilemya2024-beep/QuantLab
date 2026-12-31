import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from quantlab.platform import Store, LocalServer, validate


class PlatformTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.store=Store(Path(cls.tmp.name)/'registry')
        cls.rid=cls.store.create({'profile':'portfolio','cost_bps':12.5,'gamma':4})
        cls.result=cls.store.execute(cls.rid)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def test_invalid_configs(self):
        for v in ({'profile':'shell'},{'profile':[]},{'cost_bps':float('nan')},{'gamma':0},
                  {'path':'anything'},{'profile':'full','cost_bps':25},{'gamma':True},[] ):
            with self.subTest(config=v),self.assertRaises(ValueError): validate(v)

    def test_real_pipeline_and_persistence(self):
        self.assertEqual(self.result['status'],'succeeded',self.result.get('error'))
        reopened=Store(self.store.root)
        row=reopened.detail(self.rid)
        self.assertEqual(row['config']['cost_bps'],12.5)
        self.assertEqual(row['results']['summaries']['portfolio']['settings']['gamma'],4)
        self.assertEqual(len(row['results']['charts']['portfolio']['equal_weight']),380)
        self.assertGreater(len(row['manifest']['sources']),10)
        self.assertEqual(row['manifest']['id'],self.rid)

    def test_artifact_allowlist(self):
        self.assertIsNotNone(self.store.artifact(self.rid,'portfolio','paths.csv'))
        self.assertIsNone(self.store.artifact(self.rid,'portfolio','../../experiments.sqlite3'))
        self.assertIsNone(self.store.detail('../'))
        self.assertIsNone(self.store.artifact(self.rid,'ml','summary.json'))

    def test_immutable_claim(self):
        with self.assertRaises(ValueError): self.store.execute(self.rid)
        other=self.store.create({'profile':'ml'})
        self.assertEqual(self.store.get(other)['status'],'queued')
        self.assertTrue(self.store.claim(other))
        self.assertFalse(self.store.claim(other))
        self.store.update(other,'failed','ml','simulated interrupted stage')
        self.assertEqual(self.store.get(other)['status'],'failed')

    def test_http_read_and_validation(self):
        with LocalServer(('127.0.0.1',0),self.store) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            base=f'http://127.0.0.1:{server.server_port}'
            try:
                with urlopen(base+'/api/health',timeout=5) as response:
                    self.assertEqual(json.load(response)['status'],'ok')
                with urlopen(base+'/',timeout=5) as response:
                    self.assertIn(b'QuantLab',response.read())
                with urlopen(base+f'/api/runs/{self.rid}',timeout=5) as response:
                    self.assertEqual(json.load(response)['status'],'succeeded')
                with urlopen(base+f'/api/runs/{self.rid}/artifact/portfolio/summary.json',timeout=5) as response:
                    self.assertIn('attachment',response.headers['Content-Disposition'])
                with self.assertRaises(HTTPError) as e:
                    urlopen(Request(base+'/api/runs',data=b'{"profile":"unknown"}',headers={'Content-Type':'application/json'}),timeout=5)
                self.assertEqual(e.exception.code,400)
                with self.assertRaises(HTTPError) as e:
                    urlopen(Request(base+'/api/runs',data=b'{"profile":"portfolio"}',headers={'Content-Type':'application/json','Origin':'https://example.com'}),timeout=5)
                self.assertEqual(e.exception.code,403)
            finally:
                server.shutdown(); thread.join(timeout=5)


if __name__=='__main__': unittest.main()
