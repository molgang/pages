"""Best-effort immutable IPFS publication and honest ChemField peer status."""
from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from knitweb.core import crypto
from knitweb.ledger.node import AccountNode

from .research import canonical_hash


def _ipfs_add(path: Path, api: str) -> str:
    boundary = "----chemfield" + uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{path.name}\"\r\n"
            f"Content-Type: {mimetypes.guess_type(path.name)[0] or 'application/octet-stream'}\r\n\r\n").encode()
    body += path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    request = Request(f"{api.rstrip('/')}/api/v0/add?cid-version=1&pin=true&raw-leaves=true",
                      data=body, method="POST",
                      headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urlopen(request, timeout=60) as response:
        rows = [json.loads(line) for line in response.read().decode().splitlines() if line.strip()]
    cid = rows[-1].get("Hash") if rows else None
    if not isinstance(cid, str):
        raise RuntimeError("IPFS add returned no CID")
    return cid


def replicate_release(release_dir: Path, wallet: AccountNode, *,
                      peers: tuple[str, ...] = (), ipfs_api: str = "http://127.0.0.1:5001") -> dict[str, Any]:
    """Pin immutable artifacts and probe peers without treating a probe as replication."""
    manifest = json.loads((release_dir / "manifest.json").read_text(encoding="utf-8"))
    artifacts: dict[str, dict[str, str]] = {}
    for name in ("manifest.json", "fabric.jsonld"):
        path = release_dir / name
        item = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        try:
            item["ipfs_cid"] = _ipfs_add(path, ipfs_api)
            item["status"] = "pinned_local"
        except (URLError, OSError, RuntimeError) as exc:
            item["status"] = "ipfs_pending"
            item["error"] = type(exc).__name__
        artifacts[name] = item
    peer_status = []
    for peer in peers:
        try:
            with urlopen(peer.rstrip("/") + "/manifest.json", timeout=5) as response:
                remote = json.loads(response.read())
            peer_status.append({"peer": peer, "status": "has_same_release"
                                if remote.get("release_id") == manifest["release_id"] else "reachable_other_release"})
        except (URLError, OSError, json.JSONDecodeError):
            peer_status.append({"peer": peer, "status": "pending"})
    receipt = {"schema": "molgang.chemfield-replication-receipt.v1",
               "release_id": manifest["release_id"], "publisher": wallet.address,
               "artifacts": artifacts, "peers": peer_status,
               "issued_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat()}
    identity = {key: value for key, value in receipt.items() if key != "issued_at"}
    receipt["receipt_id"] = canonical_hash(identity)
    receipt["signature"] = crypto.sign(wallet.priv, f"chemfield-replication:{receipt['receipt_id']}".encode())
    receipt["signature_algorithm"] = "ECDSA-secp256k1-SHA256"
    (release_dir / "replication-receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return receipt
