import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from scripts.verify_candidate_evidence import verify, REQUIRED

class EvidenceArchiveTests(unittest.TestCase):
    def fixture(self, tmp, *, revision="a"*40, scan=None, duplicate=False, missing=False):
        p=Path(tmp)/"evidence.zip"
        values=[revision,"sha256:"+"b"*64,
                json.dumps(scan if scan is not None else {"Results":[{"Target":"test","Vulnerabilities":[]}]}),
                json.dumps({"paths":{"/healthz":{}}}),
                "\n".join([f"GET /test/{i} 200 PASS" for i in range(9)]+["No database row count changes from rejected requests."])]
        with zipfile.ZipFile(p,"w") as z:
            for name,value in zip(REQUIRED,values):
                if missing and name==REQUIRED[-1]: continue
                z.writestr("temp/"+name,value)
            if duplicate: z.writestr("other/"+REQUIRED[0],revision)
        raw=p.read_bytes()
        m={"schema":"fex-internal-evidence-v1","candidate":"a"*40,
           "archive_bytes":len(raw),"archive_sha256":hashlib.sha256(raw).hexdigest()}
        return p,m
    def test_verified_fixture(self):
        with tempfile.TemporaryDirectory() as t:
            p,m=self.fixture(t)
            self.assertEqual(verify(p,m)["status"],"PASS_INTERNAL_ARTIFACT_CHECK")
    def test_digest_mismatch(self):
        with tempfile.TemporaryDirectory() as t:
            p,m=self.fixture(t);m["archive_sha256"]="0"*64
            with self.assertRaisesRegex(ValueError,"digest"): verify(p,m)
    def test_wrong_revision(self):
        with tempfile.TemporaryDirectory() as t:
            p,m=self.fixture(t,revision="c"*40)
            with self.assertRaisesRegex(ValueError,"revision"): verify(p,m)
    def test_missing_or_duplicate_member(self):
        for kwargs in ({"missing":True},{"duplicate":True}):
            with self.subTest(kwargs=kwargs),tempfile.TemporaryDirectory() as t:
                p,m=self.fixture(t,**kwargs)
                with self.assertRaises(ValueError): verify(p,m)
    def test_failed_scan(self):
        with tempfile.TemporaryDirectory() as t:
            p,m=self.fixture(t,scan={"Results":[{"Vulnerabilities":[{"Severity":"HIGH"}]}]})
            with self.assertRaisesRegex(ValueError,"high or critical"): verify(p,m)
if __name__=="__main__":
    unittest.main()
