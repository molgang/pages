from pathlib import Path

from knitweb.core import crypto

from molgang.chemfield_wallet import attest_graph, load_or_create_wallet


def test_chemfield_publication_requires_and_records_a_wallet(tmp_path: Path):
    wallet_path = tmp_path / "wallet.json"
    wallet = load_or_create_wallet(wallet_path)
    assert wallet_path.exists()
    assert wallet_path.stat().st_mode & 0o077 == 0
    payload = {"schema": "molgang.chemfield-graph.v2", "metadata": {"relation_count": 10000},
               "nodes": [], "links": []}
    receipt = attest_graph(payload, wallet, tmp_path / "receipts.jsonl")
    assert crypto.verify(wallet.pub, f"chemfield-graph:{receipt['graph_hash']}".encode(), receipt["signature"])
    public = payload["metadata"]["wallet_attestation"]
    assert public["wallet_address"] == wallet.address
    assert "priv" not in str(public).lower()
