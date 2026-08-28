import json
from pathlib import Path

from molgang.research import canonical_hash, make_record, weave_records, write_ledger
from molgang.world import World


def _record(available=True, state="accepted"):
    return make_record(
        {"subject": "molten silicon", "relation": "has-unit", "object": "Pa s", "claim": "test",
         "scope": "test", "review_state": state},
        {"name": "Test source", "url": "https://example.test/source", "evidence_class": "test"},
        {"url": "https://example.test/source", "available": available, "content_sha256": "abc"},
    )


def test_research_record_is_content_addressed():
    record = _record()
    without_cid = dict(record)
    cid = without_cid.pop("cid")
    assert cid == canonical_hash(without_cid)


def test_retrieval_location_does_not_change_claim_cid():
    claim = {"subject": "silicon", "relation": "has-unit", "object": "Pa s", "claim": "test", "scope": "test"}
    source = {"name": "Test source", "url": "https://example.test/source", "evidence_class": "test"}
    first = make_record(claim, source, {"url": source["url"], "available": True, "content_sha256": "abc", "retrieved_at": "a", "snapshot_file": "a.bin"})
    second = make_record(claim, source, {"url": source["url"], "available": True, "content_sha256": "abc", "retrieved_at": "b", "snapshot_file": "b.bin"})
    assert first["cid"] == second["cid"]


def test_only_accepted_available_research_is_woven():
    world = World(path=None)
    assert weave_records([_record(), _record(False), _record(True, "candidate")], world) == 1
    assert len(world.items) == 1


def test_research_ledger_is_jsonl(tmp_path):
    path = tmp_path / "research.jsonl"
    assert write_ledger([_record()], str(path)) == 1
    assert json.loads(path.read_text()) ["schema"] == "molgang.research-ledger.v1"
    assert write_ledger([_record()], str(path)) == 1


def test_public_certificate_contract_remains_redacted():
    # The scheduled ChemField publisher calls make_pouw_certificate with an empty
    # private key and public mode; bearer export is intentionally a separate CLI flow.
    source = (Path(__file__).resolve().parents[1] / "scripts" / "research_silicon_viscosity.py").read_text()
    assert 'private_key="", include_private_key=False' in source
