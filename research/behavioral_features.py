"""Offline point-in-time behavioral features. Research only; no labels or raw PII."""
from collections import defaultdict, deque
from dataclasses import dataclass
import math
import re

DAY = 86400
WINDOW = 30 * DAY
MAX_EVENTS = 250000
MAX_ACCOUNT_EVENTS = 4096
TOKEN = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")
FEATURE_NAMES = (
    "prior_count_10m", "prior_count_24h", "prior_count_30d",
    "log_amount_over_prior_mean", "log_seconds_since_last",
    "new_device_30d", "device_missing", "no_history",
)

@dataclass(frozen=True)
class Event:
    tenant: str
    account: str
    transaction: str
    occurred: int
    observed: int
    amount_cents: int
    device: str | None


def validate(event):
    if not isinstance(event, Event):
        raise ValueError("Event required")
    for token in (event.tenant, event.account, event.transaction):
        if not isinstance(token, str) or not TOKEN.fullmatch(token):
            raise ValueError("opaque identifier required")
    if event.device is not None and (not isinstance(event.device, str) or not TOKEN.fullmatch(event.device)):
        raise ValueError("invalid device identifier")
    if (type(event.occurred) is not int or type(event.observed) is not int
        or not 0 <= event.occurred <= event.observed <= 2**53-1
        or type(event.amount_cents) is not int or not 0 <= event.amount_cents <= 100_000_000_000):
        raise ValueError("invalid event times or USD cents")


def extract(events):
    """Return features in input order. Inputs must be sorted by decision/observed time.
    Only prior events observed strictly before the current decision AND with occurrence
    strictly before the current occurrence contribute. Equal decision-time batches are
    isolated. Late events do not leak into earlier decisions. USD only by contract.
    Identifiers are partition keys, never model features. 30d window based on occurrence.
    """
    if len(events) > MAX_EVENTS:
        raise ValueError("event limit")
    hist = defaultdict(deque)
    seen = set()
    pending = []
    last = None
    results = []
    for event in events:
        validate(event)
        if last is not None and event.observed < last:
            raise ValueError("decision times must be ordered")
        if last is not None and event.observed != last:
            for old in pending:
                bucket = hist[(old.tenant, old.account)]
                if len(bucket) >= MAX_ACCOUNT_EVENTS:
                    raise ValueError("account history limit; no silent truncation")
                bucket.append(old)
            pending.clear()
        last = event.observed
        ident = (event.tenant,event.transaction)
        if ident in seen:
            raise ValueError("duplicate transaction")
        seen.add(ident)
        # Do not prune by current event time: delayed events can be out of occurrence order.
        history = hist[(event.tenant,event.account)]
        valid = [p for p in history if 0 < event.occurred-p.occurred <= WINDOW]
        count10 = sum(event.occurred-p.occurred <= 600 for p in valid)
        count24 = sum(event.occurred-p.occurred <= DAY for p in valid)
        mean = sum(p.amount_cents for p in valid)/len(valid) if valid else None
        ratio = math.log((event.amount_cents+100)/(mean+100)) if mean is not None else 0.
        since = math.log1p(event.occurred-max(p.occurred for p in valid)) if valid else 0.
        devices = {p.device for p in valid if p.device is not None}
        # Unknown device history is not treated as evidence of novelty.
        novel = int(event.device is not None and bool(devices) and event.device not in devices)
        results.append((count10,count24,len(valid),ratio,since,novel,
                        int(event.device is None),int(not valid)))
        pending.append(event)
    return results
