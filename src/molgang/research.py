"""Source-led research facts for the MOLGANG Knitweb.

Unlike :mod:`molgang.facts`, which validates PubChem formulae numerically, this
module records claims from primary technical sources.  A claim is only woven
when its source snapshot was fetched successfully and its declared review state
is ``accepted``.  This keeps game design assumptions visible as assumptions
rather than silently promoting them to physics.
"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from datetime import datetime, timezone

from .world import World

SCHEMA = "molgang.research-ledger.v1"
VERIFIER = "molgang-research-review"


def canonical_hash(value: object) -> str:
    """Content address an object using stable, Unicode-preserving JSON."""
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def fetch_snapshot(source: dict, cache_dir: str, *, timeout: int = 45) -> dict:
    """Fetch a source and retain a content-addressed snapshot.

    Network failures are recorded as unavailable; callers must not weave claims
    from an unavailable source.  Cached responses make later reviews stable.
    """
    os.makedirs(cache_dir, exist_ok=True)
    url = source["url"]
    key = hashlib.sha256(url.encode("utf-8")).hexdigest()
    checked_at = datetime.now(timezone.utc).replace(microsecond=0)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "molgang-research/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as response:
            body = response.read()
            content_type = response.headers.get_content_type()
        digest = hashlib.sha256(body).hexdigest()
        body_path = os.path.join(cache_dir, f"{key}-{digest}.bin")
        if not os.path.exists(body_path):
            with open(body_path, "wb") as fh:
                fh.write(body)
        result = {
            "url": url, "retrieved_at": checked_at.isoformat(), "content_sha256": digest,
            "bytes": len(body), "content_type": content_type, "available": True,
            "snapshot_file": os.path.basename(body_path),
        }
    except Exception as exc:  # preserve the failed evidence without inventing content
        result = {"url": url, "available": False, "error": type(exc).__name__}
    meta_path = os.path.join(cache_dir, f"{key}-{checked_at.strftime('%Y%m%dT%H%M%SZ')}.json")
    with open(meta_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, sort_keys=True, indent=2)
    return result


def make_record(claim: dict, source: dict, snapshot: dict) -> dict:
    """Build a content-addressed research record with explicit applicability."""
    record = {
        "schema": SCHEMA,
        "subject": claim["subject"], "relation": claim["relation"], "object": claim["object"],
        "claim": claim["claim"], "scope": claim["scope"],
        "review_state": claim.get("review_state", "candidate"),
        "evidence_class": source["evidence_class"],
        "source": {"name": source["name"], "url": source["url"], "published": source.get("published")},
        "snapshot": snapshot,
        "reviewed_by": VERIFIER,
        "model_status": claim.get("model_status", "research_fact"),
        "uncertainty": claim.get("uncertainty", "Use only within the stated scope."),
    }
    # Retrieval time and local cache location are operational metadata, not claim identity.
    # A stable CID means a source that did not change cannot create duplicate facts every hour.
    identity = dict(record)
    identity["snapshot"] = {k: v for k, v in snapshot.items()
                            if k not in {"retrieved_at", "snapshot_file"}}
    record["cid"] = canonical_hash(identity)
    return record


def write_ledger(records: list[dict], path: str) -> int:
    """Append new immutable claim CIDs while retaining prior evidence records."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    existing: dict[str, dict] = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                try:
                    record = json.loads(line)
                    # v1 pre-release records included a machine-local cache path in
                    # their CID.  They are superseded by the portable CID form below.
                    if "snapshot_path" in record.get("snapshot", {}):
                        continue
                    if record.get("cid"):
                        existing[record["cid"]] = record
                except json.JSONDecodeError:
                    continue
    for record in records:
        existing.setdefault(record["cid"], record)
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as fh:
        for _, record in sorted(existing.items()):
            fh.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")
    os.replace(temp, path)
    return len(existing)


def weave_records(records: list[dict], world: World) -> int:
    """Weave only source-available, explicitly accepted records."""
    accepted = [r for r in records if r["review_state"] == "accepted" and r["snapshot"].get("available")]
    for record in accepted:
        world.weave_links([{"subject": record["subject"], "relation": record["relation"],
                            "object": record["object"]}], by=VERIFIER,
                          fiber_cid=record["cid"], confirmations=1)
    return len(accepted)
