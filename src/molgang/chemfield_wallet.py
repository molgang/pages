"""Pulse-wallet attestations for ChemField publications.

Every ChemField graph publication is signed by a real local ``AccountNode``.
The graph and receipt contain only public identity and signature material; the
node snapshot is mode-0600 and must never be copied into browser exports.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from knitweb.core import crypto
from knitweb.ledger.node import AccountNode
from knitweb.store import load_node, save_node

from .research import canonical_hash


def load_or_create_wallet(path: Path) -> AccountNode:
    """Load the required service wallet, creating a random keypair only once."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return load_node(str(path))
    node = AccountNode()
    save_node(node, str(path))
    os.chmod(path, 0o600)
    return node


def attest_graph(payload: dict[str, Any], wallet: AccountNode, receipt_path: Path) -> dict[str, Any]:
    """Sign the canonical pre-attestation graph state and retain an audit receipt."""
    clean = dict(payload)
    metadata = dict(clean.get("metadata", {}))
    metadata.pop("wallet_attestation", None)
    clean["metadata"] = metadata
    graph_hash = canonical_hash(clean)
    message = f"chemfield-graph:{graph_hash}".encode("utf-8")
    signature = crypto.sign(wallet.priv, message)
    if not crypto.verify(wallet.pub, message, signature):
        raise RuntimeError("ChemField wallet signature did not verify")
    receipt = {
        "schema": "molgang.chemfield-wallet-receipt.v1",
        "graph_hash": graph_hash,
        "wallet_address": wallet.address,
        "wallet_public_key": wallet.pub,
        "signature": signature,
        "signature_algorithm": "ECDSA-secp256k1-SHA256",
        "issued_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }
    receipt["receipt_id"] = canonical_hash({key: value for key, value in receipt.items() if key != "issued_at"})
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    existing: dict[str, dict[str, Any]] = {}
    if receipt_path.exists():
        for line in receipt_path.read_text(encoding="utf-8").splitlines():
            try:
                entry = json.loads(line)
                if entry.get("receipt_id"):
                    existing[entry["receipt_id"]] = entry
            except json.JSONDecodeError:
                continue
    existing[receipt["receipt_id"]] = receipt
    receipt_path.write_text("".join(json.dumps(item, sort_keys=True) + "\n"
                                     for _, item in sorted(existing.items())), encoding="utf-8")
    payload.setdefault("metadata", {})["wallet_attestation"] = {
        "receipt_id": receipt["receipt_id"], "graph_hash": graph_hash,
        "wallet_address": wallet.address, "wallet_public_key": wallet.pub,
        "signature": signature, "signature_algorithm": receipt["signature_algorithm"],
        "status": "wallet_attested_not_network_anchored",
    }
    return receipt
