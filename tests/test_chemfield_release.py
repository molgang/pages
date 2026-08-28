from pathlib import Path

from molgang.chemfield_release import build_release, verify_release, write_release
from molgang.chemfield_wallet import load_or_create_wallet
from molgang.research import make_record


def _record() -> dict:
    return make_record(
        {"subject": "molten silicon", "relation": "has-unit", "object": "Pa s",
         "claim": "A test claim.", "scope": "test", "review_state": "accepted"},
        {"name": "Test source", "url": "https://example.test/source", "evidence_class": "test"},
        {"url": "https://example.test/source", "available": True, "content_sha256": "a" * 64},
    )


def test_release_is_fabric_woven_pulse_checkpointed_and_signed(tmp_path: Path):
    wallet = load_or_create_wallet(tmp_path / "wallet.json")
    release = build_release([_record()], wallet, timestamp=86_400, minimum_asserted_facts=1,
                            gither_root="sha256:gither-test")
    assert verify_release(release) == []
    manifest = release["manifest"]
    assert manifest["minimum_satisfied"] is True
    assert manifest["replication_status"] == "published_pending_replication"
    assert manifest["pulse_epoch"] == 1
    path = write_release(release, tmp_path / "releases")
    assert (path / "manifest.json").exists()
    assert (path / "fabric.jsonld").exists()
