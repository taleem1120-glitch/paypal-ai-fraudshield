"""Verify a downloaded CI evidence ZIP against a pinned manifest; no extraction.
This checks artifact identity and bounded internal consistency, not independent assurance.
"""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

MAX_ARCHIVE = 16*1024*1024
MAX_MEMBER = 8*1024*1024
MAX_TOTAL = 32*1024*1024
SHA = re.compile(r"[0-9a-f]{64}\Z")
REV = re.compile(r"[0-9a-f]{40}\Z")
REQUIRED = ("fraudshield-candidate-revision.txt","fraudshield-image-id.txt",
            "fraudshield-trivy.json","fraudshield-openapi.json","fraudshield-http-boundary.txt")

CASE = "00000000-0000-4000-8000-000000000002"
RECEIPT = f"/forge/cases/{CASE}/receipts/" + "0"*64
EXPECTED_HTTP = (
    "GET /healthz 200 PASS", "GET /cases 401 PASS",
    "POST /forge/cases/pilot 401 PASS",
    f"GET /forge/cases/{CASE}/receipts 401 PASS",
    f"POST {RECEIPT}/verify 401 PASS",
    f"POST {RECEIPT}/report-verify 401 PASS",
    f"POST {RECEIPT}/verify 401 PASS",
    "GET /cases 400 PASS", "POST /forge/cases/pilot 413 PASS",
)

def strict_json(raw):
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def reject_constant(value):
        raise ValueError("non-finite JSON constant")
    try:
        return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=reject_constant)
    except RecursionError as exc:
        raise ValueError("excessive JSON nesting") from exc

def verify(archive, manifest):
    if not isinstance(manifest, dict):
        raise ValueError("invalid manifest object")
    if manifest.get("schema")!="fex-internal-evidence-v1":
        raise ValueError("unknown manifest schema")
    digest=manifest.get("archive_sha256")
    revision=manifest.get("candidate")
    size=manifest.get("archive_bytes")
    if (not isinstance(digest,str) or not SHA.fullmatch(digest) or
        not isinstance(revision,str) or not REV.fullmatch(revision) or
        type(size) is not int or not 0<size<=MAX_ARCHIVE):
        raise ValueError("invalid manifest identity")
    archive=Path(archive)
    with archive.open("rb") as f:
        raw=f.read(MAX_ARCHIVE+1)
    if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("archive size or digest mismatch")
    import io
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if len(infos)>100 or sum(i.file_size for i in infos)>MAX_TOTAL:
            raise ValueError("archive expansion limit")
        members={}
        for i in infos:
            if i.is_dir():
                continue
            if i.file_size>MAX_MEMBER:
                raise ValueError("member expansion limit")
            name=i.filename.rsplit("/",1)[-1]
            if name in REQUIRED:
                if name in members:
                    raise ValueError("ambiguous evidence member")
                members[name]=i
        if set(members)!=set(REQUIRED):
            raise ValueError("required evidence missing")
        def read(name):
            with z.open(members[name]) as f:
                data=f.read(MAX_MEMBER+1)
            if len(data)>MAX_MEMBER:
                raise ValueError("member expansion limit")
            return data.decode("utf-8")
        if read(REQUIRED[0]).strip()!=revision:
            raise ValueError("candidate revision mismatch")
        image=read(REQUIRED[1]).strip()
        if not image.startswith("sha256:") or not SHA.fullmatch(image[7:]):
            raise ValueError("invalid local image identity")
        scan=strict_json(read(REQUIRED[2]))
        if not isinstance(scan,dict) or not isinstance(scan.get("Results"),list) or not scan["Results"]:
            raise ValueError("missing scan results")
        findings=0
        for result in scan["Results"]:
            if not isinstance(result,dict):
                raise ValueError("invalid scan result")
            entries = result.get("Vulnerabilities")
            if entries is None:
                entries = []
            if not isinstance(entries, list):
                raise ValueError("invalid vulnerability list")
            for item in entries:
                if not isinstance(item,dict):
                    raise ValueError("invalid vulnerability entry")
                severity = item.get("Severity")
                if severity not in ("UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL"):
                    raise ValueError("invalid vulnerability severity")
                if severity in ("HIGH","CRITICAL"):
                    findings+=1
        if findings:
            raise ValueError("high or critical findings in retained scan")
        spec=strict_json(read(REQUIRED[3]))
        if not isinstance(spec,dict) or not isinstance(spec.get("paths"),dict) or not spec["paths"]:
            raise ValueError("missing API contract")
        lines=read(REQUIRED[4]).splitlines()
        passes=[x for x in lines if x.endswith(" PASS")]
        if tuple(passes)!=EXPECTED_HTTP or "No database row count changes from rejected requests." not in lines:
            raise ValueError("incomplete HTTP boundary transcript")
    return {"status":"PASS_INTERNAL_ARTIFACT_CHECK","candidate":revision,"local_image_id":image,
            "archive_sha256":digest,"http_checks":9,"high_critical_in_retained_scan":findings,
            "limitations":"Not proof of independent audit, live Auth0, real fraud accuracy or commercial release."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("manifest",type=Path)
    a=p.parse_args()
    with a.manifest.open("rb") as f:
        raw=f.read(65537)
    if len(raw)>65536:
        p.error("manifest exceeds size limit")
    print(json.dumps(verify(a.archive,strict_json(raw)),indent=2))
if __name__=="__main__":
    main()
