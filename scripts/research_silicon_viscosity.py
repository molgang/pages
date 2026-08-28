#!/usr/bin/env python3
"""Refresh and weave reviewed silicon-control / viscosity research.

Run once for a deterministic snapshot, or repeatedly with ``--hours 10`` to
create an hourly source trail.  It never makes an unavailable source or a game
parameter into a woven fact.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from molgang.research import fetch_snapshot, make_record, weave_records, write_ledger  # noqa: E402
from molgang.research_sync import (graph_payload, publish_exports, sync_alexander,
                                   sync_neo4j, write_browser_exports)  # noqa: E402
from molgang.chemfield import build_chemfield_graph  # noqa: E402
from molgang.chemfield_wallet import attest_graph, load_or_create_wallet  # noqa: E402
from molgang.chemfield_release import build_release, verify_release, write_release  # noqa: E402
from molgang.gither_bridge import index_chemfield_publisher  # noqa: E402
from molgang.chemfield_replication import replicate_release  # noqa: E402
from molgang.certificate import make_pouw_certificate  # noqa: E402
from molgang.world import World  # noqa: E402

DATA = ROOT / "data" / "research"
LOCK = Path("/tmp/molgang_silicon_viscosity_research.lock")
ALEXANDER_RUNTIME = Path(os.environ.get("ALEXANDER_RUNTIME", "/media/knight2/EDS2/projects/alexander/runtime"))
VISCOSITY_CODE = Path("/media/knight2/EDS2/projects/molgang-web/simulation/viscosity_lab")
WALLET_PATH = Path(os.environ.get("CHEMFIELD_WALLET_PATH", str(DATA / "chemfield-wallet.json")))
SOURCES = {
    "usgs_silicon": {"name": "USGS Mineral Commodity Summaries 2026 — Silicon", "published": "2026-02-06",
        "url": "https://pubs.usgs.gov/periodicals/mcs2026/mcs2026.pdf", "evidence_class": "government_primary"},
    "doe_pv": {"name": "U.S. DOE — Solar Photovoltaic Manufacturing Basics", "published": None,
        "url": "https://www.energy.gov/cmei/systems/solar-photovoltaic-manufacturing-basics", "evidence_class": "government_primary"},
    "osti_siemens": {"name": "OSTI — polysilicon production background", "published": "2025",
        "url": "https://www.osti.gov/servlets/purl/2204411/", "evidence_class": "government_repository"},
    "nist_si": {"name": "NIST Guide to the SI, chapter 8", "published": "2015",
        "url": "https://www.nist.gov/pml/special-publication-811/nist-guide-si-chapter-8", "evidence_class": "standards_body"},
    "sato_viscosity": {"name": "Sato — Viscosity Measurement of Molten Silicon", "published": "1999",
        "url": "https://doi.org/10.19009/jjacg.26.2_14", "evidence_class": "peer_reviewed"},
}
CLAIMS = [
    {"source": "usgs_silicon", "subject": "silicon metal", "relation": "can-be-refined-into", "object": "polysilicon",
     "claim": "USGS states silicon metal may be further processed into ultra-high-purity semiconductor- or solar-grade polysilicon.",
     "scope": "Material supply-chain relation; not a recipe or yield model.", "review_state": "accepted"},
    {"source": "osti_siemens", "subject": "Siemens polysilicon process", "relation": "includes", "object": "trichlorosilane synthesis, distillation, and chemical-vapor deposition",
     "claim": "The cited OSTI report describes this sequence for Siemens polysilicon production.",
     "scope": "High-level process relation; process conditions are not represented.", "review_state": "accepted"},
    {"source": "doe_pv", "subject": "Czochralski process", "relation": "grows", "object": "monocrystalline silicon ingot from a seed crystal and melt",
     "claim": "DOE describes seed contact with molten silicon and slow upward pulling to grow a monocrystalline ingot.",
     "scope": "Conceptual crystal-growth relation; no defect or throughput prediction.", "review_state": "accepted"},
    {"source": "nist_si", "subject": "dynamic viscosity", "relation": "has-SI-unit", "object": "pascal second (Pa s)",
     "claim": "NIST specifies Pa·s for dynamic viscosity and m²/s for kinematic viscosity.",
     "scope": "Unit definition.", "review_state": "accepted"},
    {"source": "sato_viscosity", "subject": "molten silicon near melting point", "relation": "has-reported-dynamic-viscosity", "object": "about 0.58 mPa s",
     "claim": "The cited oscillating-viscometer study reports approximately 0.58 mPa·s at the melting point.",
     "scope": "Reported measurement, specific material/method/temperature; not transferable to slag or slurry.",
     "uncertainty": "Measurement method and thermal state matter; this is not a universal silicon-fluid constant.", "review_state": "accepted"},
    {"source": "nist_si", "subject": "MOLGANG ultrasound viscosity gate", "relation": "requires", "object": "calibration against its target material and operating conditions",
     "claim": "Existing game thresholds are a play-model and require calibration before being presented as physical control limits.",
     "scope": "MOLGANG simulation governance.", "model_status": "game_parameter_unvalidated",
     "uncertainty": "The NIST source establishes units, not the game's threshold values.", "review_state": "accepted"},
]

def once(cycle: int = 1) -> dict:
    DATA.mkdir(parents=True, exist_ok=True)
    cache = DATA / "cache"
    snapshots = {key: fetch_snapshot(src, str(cache)) for key, src in SOURCES.items()}
    records = [make_record(claim, SOURCES[claim["source"]], snapshots[claim["source"]]) for claim in CLAIMS]
    ledger = DATA / "silicon-viscosity-ledger.jsonl"
    write_ledger(records, str(ledger))
    world = World(path=None)
    woven = weave_records(records, world)
    world.path = str(DATA / "silicon-viscosity-web.json")
    world._save()
    ran_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    code_paths = [str(path) for path in (ROOT / "src" / "molgang" / "research.py", ROOT / "src" / "molgang" / "research_sync.py") if path.exists()]
    if VISCOSITY_CODE.exists():
        code_paths.extend(str(path) for path in sorted(VISCOSITY_CODE.glob("*.py")))
    research_payload = graph_payload(records, generated_at=ran_at, code_paths=code_paths)
    payload = build_chemfield_graph(
        research_payload=research_payload,
        elements_path=Path("/media/knight2/EDS2/projects/molgang-web/shared/elements.json"),
        subatomic_path=Path("/media/knight2/EDS2/projects/molgang-web/shared/elements-subatomic.json"),
    )
    wallet = load_or_create_wallet(WALLET_PATH)
    wallet_receipt = attest_graph(payload, wallet, DATA / "chemfield-wallet-receipts.jsonl")
    gither_root = index_chemfield_publisher(ROOT, DATA / "gither-index")
    release = build_release(records, wallet, gither_root=gither_root)
    release_errors = verify_release(release)
    if release_errors:
        raise RuntimeError("invalid ChemField release: " + "; ".join(release_errors))
    release_dir = write_release(release, DATA / "chemfield-releases")
    replication = replicate_release(release_dir, wallet, peers=("https://knitweb.art/chemfield", "https://5mart.ml/molgang"))
    payload["metadata"]["release"] = {
        "release_id": release["manifest"]["release_id"],
        "channel": release["manifest"]["release_channel"],
        "replication_status": release["manifest"]["replication_status"],
        "asserted_fact_count": release["manifest"]["asserted_fact_count"],
        "minimum_asserted_facts": release["manifest"]["minimum_asserted_facts"],
        "minimum_satisfied": release["manifest"]["minimum_satisfied"],
        "fabric_state_root": release["manifest"]["fabric_state_root"],
        "pulse_beat_cid": release["manifest"]["pulse_beat_cid"],
        "replication_receipt_id": replication["receipt_id"],
        "ipfs": replication["artifacts"],
    }
    browser = write_browser_exports(payload, [DATA / "explorer-graph.json", ROOT / "web" / "explorer-graph.json",
                                               ROOT / "php" / "public" / "explorer-graph.json"])
    for public_manifest in (ROOT / "web" / "chemfield-manifest.json", ROOT / "php" / "public" / "chemfield-manifest.json"):
        public_manifest.write_text(json.dumps(release["manifest"], sort_keys=True, indent=2) + "\n", encoding="utf-8")
    for public_receipt in (ROOT / "web" / "chemfield-replication-receipt.json", ROOT / "php" / "public" / "chemfield-replication-receipt.json"):
        public_receipt.write_text(json.dumps(replication, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    graph_sha256 = __import__("hashlib").sha256((ROOT / "web" / "explorer-graph.json").read_bytes()).hexdigest()
    certificate_path = ROOT / "web" / "chemfield-release-certificate.pdf"
    make_pouw_certificate(
        address=wallet.address, public_key=wallet.pub, private_key="", include_private_key=False,
        pulses_used=0, pls_balance=wallet.balance("PLS"), holder="ChemField publisher wallet",
        work_summary={"source_fact_atoms": release["manifest"]["asserted_fact_count"],
                      "fabric_nodes": len(release["fabric"]["@graph"]),
                      "release_pending_replication": 1},
        knowledge_asset={"schema": release["manifest"]["schema"], "sha256": graph_sha256,
                         "nodes": payload["metadata"]["node_count"],
                         "relations": payload["metadata"]["relation_count"]},
        provenance={"ual": release["manifest"]["anchor_receipt"]["external_ref"],
                    "nodes": len(release["fabric"]["@graph"]), "edges": release["manifest"]["asserted_fact_count"],
                    "verified": True}, out_path=str(certificate_path),
    )
    (ROOT / "php" / "public" / certificate_path.name).write_bytes(certificate_path.read_bytes())
    # Research sinks remain compact and source-led; the complete graph is the browser/ChemField view.
    alexander = sync_alexander(records, research_payload, ALEXANDER_RUNTIME)
    neo4j = sync_neo4j(research_payload, DATA / "neo4j-retry.jsonl")
    publish = publish_exports(DATA / "explorer-graph.json")
    report = {"schema": "molgang.research-run.v1", "ran_at": ran_at, "cycle": cycle,
              "sources": len(SOURCES), "available_sources": sum(bool(v.get("available")) for v in snapshots.values()),
              "records": len(records), "woven": woven, "ledger": str(ledger), "browser_exports": browser,
              "wallet": {"address": wallet.address, "public_key": wallet.pub,
                         "receipt_id": wallet_receipt["receipt_id"]},
              "release": {"directory": str(release_dir), "release_id": release["manifest"]["release_id"],
                          "replication_status": release["manifest"]["replication_status"],
                          "asserted_fact_count": release["manifest"]["asserted_fact_count"],
                          "gither_index_root": gither_root,
                          "replication_receipt_id": replication["receipt_id"]},
              "alexander": alexander, "neo4j": neo4j, "publish": publish,
              "chat_context": "research directive only; not a factual source"}
    (DATA / "latest-run.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    with (DATA / "run-history.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(report, sort_keys=True) + "\n")
    return report

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hours", type=float, default=0, help="repeat for this many hours (0 = once)")
    ap.add_argument("--interval-seconds", type=int, default=3600)
    ap.add_argument("--cycles", type=int, default=0, help="exact number of cycles; overrides --hours")
    args = ap.parse_args()
    deadline = time.monotonic() + max(0, args.hours) * 3600
    with LOCK.open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(json.dumps({"ok": True, "skipped": True, "reason": "another session is active"}))
            return 0
        cycle = 0
        while True:
            cycle += 1
            print(json.dumps(once(cycle), sort_keys=True), flush=True)
            if args.cycles and cycle >= args.cycles:
                return 0
            if not args.cycles and (not args.hours or time.monotonic() >= deadline):
                return 0
            time.sleep(max(60, args.interval_seconds))

if __name__ == "__main__":
    raise SystemExit(main())
