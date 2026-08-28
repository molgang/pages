"""Adapters from the source-led research ledger to local knowledge surfaces.

The ledger remains canonical.  All sinks are derived, idempotent views; failed
optional services retain a small retry spool instead of losing a claim.
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import time
from pathlib import Path
from typing import Any

from .research import canonical_hash


def _atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)


def graph_payload(records: list[dict], *, generated_at: str, code_paths: list[str]) -> dict:
    """Return the browser/GitNexus-friendly graph with source metadata on links."""
    nodes: dict[str, dict] = {}
    links: list[dict] = []
    def node(name: str, group: str, desc: str) -> str:
        ident = "research:" + canonical_hash(name)[:16]
        nodes.setdefault(ident, {"id": ident, "name": name, "group": group, "val": 7,
                                "desc": desc})
        return ident
    for record in records:
        source = record["source"]
        src = node(record["subject"], "research concept", record["scope"])
        dst = node(record["object"], "research concept", record["scope"])
        source_id = node(source["name"], "source", source["url"])
        links.extend([
            {"source": src, "target": dst, "rel": record["relation"], "cid": record["cid"],
             "review_state": record["review_state"], "model_status": record["model_status"],
             "evidence_class": record["evidence_class"], "source_url": source["url"],
             "uncertainty": record["uncertainty"], "color": "#46c4ad" if record["model_status"] == "research_fact" else "#f4b41a"},
            {"source": source_id, "target": src, "rel": "supports", "cid": record["cid"],
             "review_state": record["review_state"], "source_url": source["url"], "color": "#6aa3d6"},
        ])
    for path in code_paths:
        code_id = node(path, "simulation code", "Locally indexed implementation relevant to this research.")
        for record in records:
            if record["model_status"] != "game_parameter_unvalidated":
                continue
            links.append({"source": code_id, "target": node(record["subject"], "research concept", record["scope"]),
                          "rel": "implements-model-for", "cid": record["cid"],
                          "review_state": record["review_state"], "model_status": record["model_status"],
                          "source_url": record["source"]["url"], "color": "#f4b41a"})
    return {"schema": "molgang.chemfield-graph.v1", "generated_at": generated_at,
            "name": "Silicon & viscosity research", "nodes": sorted(nodes.values(), key=lambda r: r["id"]),
            "links": links}


def write_browser_exports(payload: dict, destinations: list[Path]) -> list[str]:
    for path in destinations:
        _atomic_json(path, payload)
    return [str(path) for path in destinations]


def sync_alexander(records: list[dict], payload: dict, runtime: Path) -> dict:
    """Idempotently update Alexander's SQLite LightRAG and a dedicated GitNexus view."""
    runtime.mkdir(parents=True, exist_ok=True)
    graph_path = runtime / "gitnexus" / "molgang_silicon_viscosity.json"
    _atomic_json(graph_path, {"schema": "gitnexus-lite/v1", "project": "molgang-silicon-viscosity",
                              "generated_at": payload["generated_at"], "nodes": payload["nodes"], "edges": payload["links"]})
    db_path = runtime / "lightrag.db"
    if not db_path.exists():
        return {"gitnexus": str(graph_path), "lightrag": "skipped: database unavailable", "inserted": 0}
    con = sqlite3.connect(db_path, timeout=30)
    con.execute("PRAGMA busy_timeout = 30000")
    inserted = 0
    try:
        for record in records:
            context = json.dumps({"cid": record["cid"], "source_url": record["source"]["url"],
                                  "review_state": record["review_state"], "model_status": record["model_status"]}, sort_keys=True)
            # Content/source identity prevents a new retrieval timestamp from duplicating
            # semantic LightRAG facts; the CID remains in context for provenance lookup.
            exists = con.execute("SELECT 1 FROM facts WHERE source = ? AND content = ? LIMIT 1",
                                 ("molgang-silicon-research", record["claim"])).fetchone()
            if not exists:
                con.execute("INSERT INTO facts(kind, content, context, source, created_at) VALUES(?,?,?,?,?)",
                            ("fact", record["claim"], context, "molgang-silicon-research", time.time()))
                inserted += 1
        for item in payload["nodes"]:
            con.execute("INSERT OR IGNORE INTO entities(name, kind, description) VALUES(?,?,?)",
                        (item["name"], item["group"], item["desc"]))
        for link in payload["links"]:
            src = con.execute("SELECT id FROM entities WHERE name=?", (next(n["name"] for n in payload["nodes"] if n["id"] == link["source"]),)).fetchone()
            dst = con.execute("SELECT id FROM entities WHERE name=?", (next(n["name"] for n in payload["nodes"] if n["id"] == link["target"]),)).fetchone()
            if src and dst:
                con.execute("INSERT OR REPLACE INTO relations(src_id,dst_id,kind,evidence) VALUES(?,?,?,?)",
                            (src[0], dst[0], link["rel"], link.get("cid", "")))
        con.commit()
    finally:
        con.close()
    return {"gitnexus": str(graph_path), "lightrag": str(db_path), "inserted": inserted}


def sync_neo4j(payload: dict, spool_path: Path) -> dict:
    """MERGE the graph if Neo4j is online, otherwise retain the exact payload."""
    try:
        from neo4j import GraphDatabase  # optional dependency
        uri = os.environ.get("NEO4J_URL", "bolt://127.0.0.1:7687")
        driver = GraphDatabase.driver(uri, auth=(os.environ.get("NEO4J_USER", "neo4j"), os.environ.get("NEO4J_PASSWORD", "")))
        with driver.session() as session:
            for node in payload["nodes"]:
                session.run("MERGE (n:ResearchEntity {id:$id}) SET n += $props", id=node["id"], props=node)
            for link in payload["links"]:
                session.run("MATCH (a:ResearchEntity {id:$src}),(b:ResearchEntity {id:$dst}) MERGE (a)-[r:RELATION {cid:$cid, rel:$rel}]->(b) SET r += $props",
                            src=link["source"], dst=link["target"], cid=link.get("cid", ""), rel=link["rel"], props=link)
        driver.close()
        if spool_path.exists():
            spool_path.unlink()
        return {"status": "synced", "nodes": len(payload["nodes"]), "links": len(payload["links"])}
    except Exception as exc:
        spool_path.parent.mkdir(parents=True, exist_ok=True)
        with spool_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, sort_keys=True) + "\n")
        return {"status": "spooled", "error": type(exc).__name__, "spool": str(spool_path)}


def publish_exports(artifact: Path) -> dict:
    """Run configured deploy commands; primary and fallback are never conflated."""
    result: dict[str, Any] = {"artifact": str(artifact), "targets": {}}
    for name, env_name in (("knitweb.art", "KNITWEB_ART_DEPLOY_COMMAND"), ("5mart.ml", "FIVEMART_DEPLOY_COMMAND")):
        command = os.environ.get(env_name, "").strip()
        if not command:
            result["targets"][name] = {"ok": False, "error": f"{env_name} is not configured"}
            continue
        proc = subprocess.run(command.replace("{artifact}", str(artifact)), shell=True, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300, check=False)
        result["targets"][name] = {"ok": proc.returncode == 0, "returncode": proc.returncode,
                                   "output_tail": (proc.stdout or "")[-1000:]}
    return result
