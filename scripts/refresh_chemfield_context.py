#!/usr/bin/env python3
"""Enrich and re-attest the checked-in ChemField browser projection.

Use this when the large chemistry snapshot is already available but its upstream
periodic-table source files are not mounted on the publisher.  The command adds
the display-label contract plus the clearly scoped Big Chemistry/VANELEX context
and writes the exact same signed projection to every static mirror.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from molgang.chemfield import enrich_chemfield_graph  # noqa: E402
from molgang.chemfield_wallet import attest_graph, load_or_create_wallet  # noqa: E402


def _atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def main() -> int:
    source = ROOT / "web" / "explorer-graph.json"
    graph = enrich_chemfield_graph(json.loads(source.read_text(encoding="utf-8")))
    research_dir = ROOT / "data" / "research"
    wallet = load_or_create_wallet(research_dir / "chemfield-wallet.json")
    receipt = attest_graph(graph, wallet, research_dir / "chemfield-wallet-receipts.jsonl")
    destinations = (
        research_dir / "explorer-graph.json",
        ROOT / "web" / "explorer-graph.json",
        ROOT / "php" / "public" / "explorer-graph.json",
    )
    for destination in destinations:
        _atomic_json(destination, graph)
    print(json.dumps({
        "nodes": len(graph["nodes"]),
        "links": len(graph["links"]),
        "graph_sha256": hashlib.sha256(
            (ROOT / "web" / "explorer-graph.json").read_bytes()
        ).hexdigest(),
        "wallet_receipt": receipt["receipt_id"],
        "outputs": [str(destination) for destination in destinations],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
