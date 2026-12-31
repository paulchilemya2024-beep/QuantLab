import tempfile
import unittest
from pathlib import Path
from quantlab.platform import Store
from quantlab.release import validate_release


class ReleaseTests(unittest.TestCase):
    def test_async_end_to_end_reproducibility(self):
        with tempfile.TemporaryDirectory() as d:
            report=validate_release(Path(d),"derivatives")
            self.assertEqual(report["stages"],["derivatives"])
            self.assertEqual(report["http_artifacts_verified"],4)
            self.assertEqual(report["repeat_data_artifacts_identical"],3)
            self.assertTrue(report["dashboard_identical"])
            self.assertTrue(report["source_fingerprints_identical"])

    def test_tamper_detection_and_dashboard(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d);rid=store.create({"profile":"microstructure"})
            result=store.execute(rid);self.assertEqual(result["status"],"succeeded",result.get("error"))
            valid=store.verify(rid)
            self.assertTrue(valid["ok"]);self.assertTrue(valid["dashboard_verified"])
            root=Path(d)/rid
            f=root/"microstructure"/"fills.csv"
            f.write_bytes(f.read_bytes()+b"tamper")
            self.assertFalse(store.verify(rid)["ok"])
            self.assertIsNone(store.artifact(rid,"microstructure","fills.csv"))
            (root/"dashboard.json").write_text("{}")
            changed=store.verify(rid)
            self.assertFalse(changed["dashboard_verified"])
            self.assertFalse(changed["ok"])

    def test_unlisted_artifact_and_missing_run(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d);rid=store.create({"profile":"microstructure"})
            self.assertEqual(store.execute(rid)["status"],"succeeded")
            (Path(d)/rid/"microstructure"/"unexpected.csv").write_text("a")
            self.assertFalse(store.verify(rid)["ok"])
            self.assertFalse(store.verify("invalid")["ok"])


if __name__=="__main__":unittest.main()
