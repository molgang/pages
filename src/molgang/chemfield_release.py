"""Canonical ChemField releases woven into Knitweb Fabric and Pulse.

The browser graph is a projection, never the authority.  A release first weaves
source-backed FactAtoms into a content-addressed Fabric Web, checkpoints its
state with Pulse and signs the result using the configured publisher wallet.
The direct-publisher policy is honest about its state: it is published before
peer replication, but is marked ``published_pending_replication`` until peers
acknowledge the release CID.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from knitweb.anchor import AnchorReceipt, LocalAnchorBackend, Notary, verify_receipt
from knitweb.core import canonical, crypto
from knitweb.core.pulse import Pulse
from knitweb.fabric.items import checkpoint, web_state_root
from knitweb.fabric.jsonld import export_web, import_web
from knitweb.fabric.web import Web
from knitweb.ledger.node import AccountNode

from .research import canonical_hash

SCHEMA = "molgang.chemfield-release.v1"
MINIMUM_ASSERTED_FACTS = 10_000


def _asserted(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Admit only source-available, explicitly accepted research records."""
    return sorted((record for record in records
                   if record.get("review_state") == "accepted"
                   and record.get("snapshot", {}).get("available")
                   and record.get("model_status", "research_fact") == "research_fact"),
                  key=lambda record: record["cid"])


def _fact_record(record: dict[str, Any]) -> dict[str, Any]:
    source = record["source"]
    snapshot = record["snapshot"]
    return {
        "kind": "chemfield-fact-atom",
        "fact_cid": record["cid"],
        "subject": record["subject"],
        "predicate": record["relation"],
        "object": record["object"],
        "claim": record["claim"],
        "scope": record["scope"],
        "authority": "asserted",
        "evidence_class": record["evidence_class"],
        "source_name": source["name"],
        "source_url": source["url"],
        "source_content_sha256": snapshot["content_sha256"],
        "reviewed_by": record["reviewed_by"],
    }


def _release_identity(manifest: dict[str, Any]) -> dict[str, Any]:
    identity = dict(manifest)
    identity.pop("release_id", None)
    identity.pop("signature", None)
    identity.pop("published_at", None)
    return identity


def build_release(records: list[dict[str, Any]], wallet: AccountNode, *,
                  gither_root: str = "unavailable", timestamp: int | None = None,
                  minimum_asserted_facts: int = MINIMUM_ASSERTED_FACTS) -> dict[str, Any]:
    """Create a signed Fabric/Pulse release without claiming peer replication."""
    timestamp = int(time.time()) if timestamp is None else int(timestamp)
    accepted = _asserted(records)
    web = Web()
    source_cids: dict[str, str] = {}
    fact_cids: list[str] = []
    for record in accepted:
        source_key = record["snapshot"]["content_sha256"]
        source_cid = source_cids.get(source_key)
        if source_cid is None:
            source_cid = web.weave({
                "kind": "chemfield-source-snapshot",
                "name": record["source"]["name"], "url": record["source"]["url"],
                "evidence_class": record["evidence_class"], "content_sha256": source_key,
            })
            source_cids[source_key] = source_cid
        fact = _fact_record(record)
        fact_cid = web.weave(fact)
        fact_cids.append(fact_cid)
        web.link(source_cid, fact_cid, "asserts", 1)
        for label, value in (("subject", record["subject"]), ("object", record["object"])):
            entity = web.weave({"kind": "chemfield-entity", "label": value})
            web.link(fact_cid, entity, f"has-{label}", 1)
    state_root = web_state_root(web)
    pulse = Pulse(interval_s=86_400, genesis_ts=0)
    beat = pulse.beat(timestamp=timestamp, state_root=state_root)
    fabric_checkpoint = checkpoint(web, beat)
    checkpoint_cid = fabric_checkpoint.weave(web)
    receipt = Notary(wallet.priv).anchor(fabric_checkpoint, LocalAnchorBackend(), timestamp)
    if not verify_receipt(receipt, fabric_checkpoint):
        raise RuntimeError("ChemField Fabric checkpoint receipt did not verify")
    manifest = {
        "schema": SCHEMA,
        "release_channel": "publisher_attested",
        "replication_status": "published_pending_replication",
        "asserted_fact_count": len(accepted),
        "derived_relation_count": 0,
        "minimum_asserted_facts": int(minimum_asserted_facts),
        "minimum_satisfied": len(accepted) >= int(minimum_asserted_facts),
        "fact_cids": fact_cids,
        "source_cids": sorted(source_cids.values()),
        "fabric_state_root": state_root,
        "fabric_checkpoint_cid": checkpoint_cid,
        "pulse_beat_cid": beat.cid,
        "pulse_epoch": beat.epoch,
        "anchor_receipt": {**receipt.__dict__, "verified": True},
        "publisher": {"address": wallet.address, "public_key": wallet.pub,
                      "pls_balance": wallet.balance("PLS")},
        "gither_index_root": gither_root,
    }
    release_id = canonical_hash(_release_identity(manifest))
    signature = crypto.sign(wallet.priv, f"chemfield-release:{release_id}".encode("utf-8"))
    if not crypto.verify(wallet.pub, f"chemfield-release:{release_id}".encode("utf-8"), signature):
        raise RuntimeError("ChemField release signature did not verify")
    manifest.update({"release_id": release_id, "signature": signature, "published_at": timestamp})
    return {"manifest": manifest, "fabric": export_web(web)}


def verify_release(release: dict[str, Any]) -> list[str]:
    """Return release validation errors; no error means the local proof chain holds."""
    errors: list[str] = []
    manifest = release.get("manifest", {})
    try:
        web = import_web(release["fabric"])
    except Exception as exc:
        return [f"invalid fabric export: {type(exc).__name__}"]
    # A checkpoint commits the state immediately *before* the checkpoint node is
    # woven. Reconstruct that exact pre-checkpoint graph for verification.
    pre_checkpoint = Web()
    for record in web.nodes.values():
        if record.get("kind") != "fabric-checkpoint":
            pre_checkpoint.weave(record)
    for source in list(pre_checkpoint.nodes):
        for edge in web.outgoing_edges(source):
            if edge.dst in pre_checkpoint.nodes:
                pre_checkpoint.link(edge.src, edge.dst, edge.rel, edge.weight,
                                    metadata=web.edge_metadata(edge))
    if web_state_root(pre_checkpoint) != manifest.get("fabric_state_root"):
        errors.append("fabric state root mismatch")
    expected_id = canonical_hash(_release_identity(manifest))
    if expected_id != manifest.get("release_id"):
        errors.append("release identity mismatch")
    publisher = manifest.get("publisher", {})
    message = f"chemfield-release:{manifest.get('release_id', '')}".encode("utf-8")
    if not crypto.verify(publisher.get("public_key", ""), message, manifest.get("signature", "")):
        errors.append("publisher signature invalid")
    try:
        receipt_data = dict(manifest["anchor_receipt"])
        receipt_data.pop("verified", None)
        receipt = AnchorReceipt(**receipt_data)
        if not receipt.verify() or receipt.state_root != manifest.get("fabric_state_root"):
            errors.append("anchor receipt invalid")
    except (KeyError, TypeError, ValueError):
        errors.append("anchor receipt malformed")
    if manifest.get("minimum_satisfied") and manifest.get("asserted_fact_count", 0) < manifest.get("minimum_asserted_facts", 0):
        errors.append("minimum asserted-fact status is false")
    return errors


def write_release(release: dict[str, Any], directory: Path) -> Path:
    """Store immutable release and its self-checking Fabric export by release id."""
    release_id = release["manifest"]["release_id"]
    target = directory / release_id
    target.mkdir(parents=True, exist_ok=True)
    (target / "manifest.json").write_text(json.dumps(release["manifest"], sort_keys=True, indent=2) + "\n", encoding="utf-8")
    (target / "fabric.jsonld").write_text(json.dumps(release["fabric"], sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return target
