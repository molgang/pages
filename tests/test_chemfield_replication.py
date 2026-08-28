import json
from pathlib import Path

from molgang.chemfield_replication import replicate_release
from molgang.chemfield_wallet import load_or_create_wallet


def test_replication_receipt_stays_honest_when_ipfs_or_peers_are_offline(tmp_path: Path):
    release = tmp_path / "release"; release.mkdir()
    (release / "manifest.json").write_text(json.dumps({"release_id": "release-1"}))
    (release / "fabric.jsonld").write_text("{}")
    receipt = replicate_release(release, load_or_create_wallet(tmp_path / "wallet.json"),
                                peers=("http://127.0.0.1:1",), ipfs_api="http://127.0.0.1:1")
    assert receipt["peers"][0]["status"] == "pending"
    assert receipt["artifacts"]["manifest.json"]["status"] == "ipfs_pending"
    assert (release / "replication-receipt.json").exists()
