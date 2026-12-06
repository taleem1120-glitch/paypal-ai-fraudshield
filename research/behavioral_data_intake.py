"""Offline behavioral dataset intake. No network, secrets, or raw record export.
Tokens must be supplied by the authorized data owner; format checks do not prove
pseudonymization or permission. Unknown labels remain in the history, not metrics.
"""
import csv
import io
import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from research.behavioral_features import Event, validate, extract, MAX_EVENTS

HEADER = ("tenant_token","account_token","transaction_token","occurred_at_epoch",
          "observed_at_epoch","amount_usd_cents","device_token","country_mismatch",
          "new_account","unusual_activity","fraud_label","label_available_at_epoch")
TOKEN = re.compile(r"[0-9a-f]{64}\Z")
INTEGER = re.compile(r"(0|[1-9][0-9]{0,15})\Z")
MAX_BYTES = 100*1024*1024

@dataclass(frozen=True)
class Observation:
    event: Event
    flags: tuple
    label: int | None
    available: int | None

def integer(value):
    if not INTEGER.fullmatch(value):
        raise ValueError("invalid unsigned integer")
    return int(value)

def optional_binary(value):
    if value == "":
        return None
    if value not in ("0","1"):
        raise ValueError("invalid binary value")
    return int(value)

def parse(raw):
    if not isinstance(raw,bytes) or len(raw)>MAX_BYTES:
        raise ValueError("invalid input size")
    reader=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
    if tuple(next(reader,[]))!=HEADER:
        raise ValueError("unexpected exact header")
    rows=[]; seen=set(); last=-1
    for n,r in enumerate(reader,2):
        try:
            if len(r)!=len(HEADER) or len(rows)>=MAX_EVENTS:
                raise ValueError("row shape or count")
            for token in r[:3]+([r[6]] if r[6] else []):
                if not TOKEN.fullmatch(token):
                    raise ValueError("expected opaque 256-bit lowercase hex token")
            e=Event(r[0],r[1],r[2],integer(r[3]),integer(r[4]),integer(r[5]),r[6] or None)
            validate(e)
            if e.observed<last or (e.tenant,e.transaction) in seen:
                raise ValueError("unordered decisions or duplicate transaction")
            flags=tuple(optional_binary(x) for x in r[7:10])
            label=optional_binary(r[10])
            available=integer(r[11]) if r[11] else None
            if (label is None)!=(available is None):
                raise ValueError("label and availability must both exist or both be unknown")
            if available is not None and not e.observed<=available<=2**53-1:
                raise ValueError("label predates decision or out of bounds")
            rows.append(Observation(e,flags,label,available))
            seen.add((e.tenant,e.transaction));last=e.observed
        except (ValueError,TypeError,OverflowError):
            # Do not leak source row contents in logs.
            raise ValueError(f"invalid dataset row {n}") from None
    if not rows: raise ValueError("empty dataset")
    return rows

def read(path):
    with Path(path).open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    return parse(raw),sha256(raw).hexdigest()

def cohorts(rows,cutoffs):
    """Split by decision time, with labels actually available by each boundary.
    Feature history includes unlabeled events, but labels never enter extraction.
    No unknown input flags are silently treated as false.
    """
    if (len(cutoffs)!=3 or any(type(x) is not int for x in cutoffs)
        or not 0<cutoffs[0]<cutoffs[1]<cutoffs[2]<=2**53-1):
        raise ValueError("invalid cutoffs")
    if any(r.event.observed>=cutoffs[2] for r in rows):
        raise ValueError("events beyond evaluation as-of boundary")
    features=extract([r.event for r in rows])
    output=[]
    for lo,hi in zip((0,*cutoffs[:-1]),cutoffs):
        period=[i for i,r in enumerate(rows) if lo<=r.event.observed<hi]
        mature=[i for i in period if rows[i].available is not None and rows[i].available<=hi]
        scored=[i for i in mature if None not in rows[i].flags]
        output.append(dict(period=period,mature=mature,scored=scored))
    return features,output
