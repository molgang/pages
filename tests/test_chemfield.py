import json
from pathlib import Path

from molgang.chemfield import MINIMUM_RELATIONS, enrich_chemfield_graph


ROOT = Path(__file__).resolve().parents[1]
WEB_GRAPH = ROOT / "web" / "explorer-graph.json"


def test_complete_chemfield_keeps_chem_web_element_ids_and_minimum_scale():
    graph = enrich_chemfield_graph(json.loads(WEB_GRAPH.read_text()))
    assert graph["metadata"]["relation_count"] >= MINIMUM_RELATIONS
    assert graph["metadata"]["satisfies_minimum"] is True
    nodes = {node["id"]: node for node in graph["nodes"]}
    assert nodes["element:Si"]["lab"] == "Si"
    assert any(link["rel"] == "contains-element" and link["target"] == "element:O" for link in graph["links"])


def test_chemfield_includes_big_chemistry_and_clearly_scoped_vanelex_context():
    graph = enrich_chemfield_graph(json.loads(WEB_GRAPH.read_text()))
    nodes = {node["id"]: node for node in graph["nodes"]}
    assert nodes["programme:big-chemistry"]["label"] == "Big Chemistry"
    assert nodes["organisation:oost-nl"]["label"] == "Oost NL"
    assert nodes["project:vanelex"]["context"] == "user-provided project brief"
    assert nodes["organisation:tno"]["source_url"].startswith("https://oostnl.nl/")
    assert all(node.get("label") for node in graph["nodes"])
    assert any(
        link["source"] == "project:vanelex"
        and link["target"] == "programme:big-chemistry"
        and link["evidence_class"] == "project_context_user_provided"
        for link in graph["links"]
    )
