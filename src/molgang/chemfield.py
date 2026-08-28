"""Build the merged, provenance-preserving ChemField browser graph.

The game used to export only the small research ledger.  The immersive chem-web
also needs stable ``element:<symbol>`` nodes, molecular composition and reaction
links.  This module joins those views without promoting game text or model output
to research evidence.  Large comparative portions are deterministic consequences
of the source periodic-table values and are labelled as ``derived_exact``.
"""
from __future__ import annotations

import json
from ipaddress import ip_address
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from . import chemistry

SCHEMA = "molgang.chemfield-graph.v2"
MINIMUM_RELATIONS = 10_000
BIG_CHEMISTRY_SOURCE = "https://oostnl.nl/en/big-chemistry-startup-program"


# The graph is published as a static asset.  Paths from a workstation are
# neither useful nor safe in that asset: browsers cannot open them and they
# disclose an implementation layout.  Give research-code nodes a meaningful
# public title instead, while retaining the canonical node identifier.
_PRIVATE_PATH_MARKERS = ("/media/", "/home/", "file://", "local://")
_RESEARCH_COMPONENT_TITLES = {
    "ultrasound.py": (
        "Ultrasound viscosity measurement",
        "Simulation component for ultrasonic measurement and viscosity analysis.",
    ),
    "test_ultrasound.py": (
        "Ultrasound measurement checks",
        "Verification component for the ultrasonic viscosity-measurement model.",
    ),
    "viscosity_core.py": (
        "Viscosity model core",
        "Core numerical component for the viscosity simulation route.",
    ),
    "test_viscosity_core.py": (
        "Viscosity model checks",
        "Verification component for the viscosity-model core.",
    ),
    "river_flow.py": (
        "River-flow viscosity model",
        "Simulation component for flow and viscosity behaviour.",
    ),
    "test_river_flow.py": (
        "River-flow model checks",
        "Verification component for the flow-and-viscosity model.",
    ),
    "viscosity_gui.py": (
        "Viscosity laboratory interface",
        "Interactive interface component for the viscosity laboratory.",
    ),
    "demo_headless.py": (
        "Headless viscosity demonstration",
        "Non-visual demonstration component for the viscosity simulation.",
    ),
    "smoke_gui.py": (
        "Laboratory interface smoke check",
        "Basic check component for the viscosity-laboratory interface.",
    ),
    "__init__.py": (
        "Viscosity laboratory package",
        "Package component for the viscosity-laboratory simulation.",
    ),
    "research.py": (
        "Research graph assembly",
        "Component that assembles research evidence into the ChemField graph.",
    ),
    "research_sync.py": (
        "Research synchronisation",
        "Component that synchronises research material for the ChemField graph.",
    ),
}


def _is_private_reference(value: Any) -> bool:
    """Whether a value would expose a local-only path or endpoint."""
    if not isinstance(value, str):
        return False
    lowered = value.strip().lower()
    return any(marker in lowered for marker in _PRIVATE_PATH_MARKERS)


def _is_public_url(value: Any) -> bool:
    """Allow only externally reachable HTTP(S) source links in the browser graph."""
    if not isinstance(value, str) or not value.strip():
        return False
    parsed = urlparse(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False
    try:
        return not ip_address(parsed.hostname).is_private
    except ValueError:
        return parsed.hostname.lower() not in {"localhost", "localhost.localdomain"}


def _research_component_copy(value: str) -> tuple[str, str]:
    """Convert an unpublished source path to a neutral, useful public title."""
    filename = Path(value.replace("\\", "/")).name
    if filename in _RESEARCH_COMPONENT_TITLES:
        return _RESEARCH_COMPONENT_TITLES[filename]
    stem = Path(filename).stem.replace("_", " ").replace("-", " ").strip()
    readable = stem.title() if stem else "Research component"
    return (
        f"Research component · {readable}",
        "Implementation component relevant to this ChemField research route.",
    )


def _redact_private_values(value: Any) -> Any:
    """Remove any residual private path from structured public metadata."""
    if isinstance(value, str):
        return "Internal research reference" if _is_private_reference(value) else value
    if isinstance(value, list):
        return [_redact_private_values(item) for item in value]
    if isinstance(value, dict):
        return {key: _redact_private_values(item) for key, item in value.items()}
    return value


def _node(nodes: dict[str, dict[str, Any]], ident: str, name: str, group: str,
          desc: str, **extra: Any) -> str:
    record = {"id": ident, "name": name, "group": group, "desc": desc,
              "val": 4, **extra}
    # ``label`` is a stable, human-readable display field.  The 3D viewer keeps
    # it separate from the canonical identifier, so labels survive a live-graph
    # refresh and can be searched or rendered next to focused knots.
    record.setdefault("label", name)
    nodes.setdefault(ident, record)
    return ident


def _link(links: list[dict[str, Any]], source: str, target: str, rel: str, *,
          evidence_class: str = "derived_exact", source_url: str = "", **extra: Any) -> None:
    links.append({"source": source, "target": target, "rel": rel,
                  "evidence_class": evidence_class, "source_url": source_url,
                  "color": "#46c4ad" if evidence_class == "derived_exact" else "#6aa3d6",
                  **extra})


def _add_big_chemistry_ecosystem(nodes: dict[str, dict[str, Any]],
                                 links: list[dict[str, Any]]) -> None:
    """Add a small, explicitly scoped programme and VANELEX context island.

    The Big Chemistry programme relationships below are attributable to the
    public Oost NL programme page.  The VANELEX relations are deliberately
    labelled ``project_context_user_provided``: they describe the project
    context supplied for the proposal, not a claim that a grant has been awarded
    or that any named organisation has accepted a formal partnership.
    """
    source = BIG_CHEMISTRY_SOURCE
    programme = _node(
        nodes, "programme:big-chemistry", "Big Chemistry", "innovation programme",
        "Dutch National Growth Fund programme for formulation innovation with chemistry, AI, data and robotics.",
        val=15, aliases=["BigChem", "Big Chemistry Startup Program"], source_url=source,
    )
    oost_nl = _node(
        nodes, "organisation:oost-nl", "Oost NL", "programme delivery partner",
        "Implements the national Big Chemistry grant scheme under mandate from the Ministry of Education, Culture and Science.",
        val=12, aliases=["OostNL"], source_url=source,
    )
    robotics = _node(
        nodes, "capability:ai-data-robotics", "AI, data & robotics", "Big Chemistry capability",
        "The integrated experimental chemistry, automation and data-driven modelling capability targeted by the programme.",
        val=10, source_url=source,
    )
    electrolytes = _node(
        nodes, "application:electrolytes", "Electrolytes", "Big Chemistry application area",
        "Electrolytes are named as an application area in the Big Chemistry Startup Program.",
        val=9, source_url=source,
    )
    novio = _node(
        nodes, "organisation:novio-tech-campus", "Novio Tech Campus", "programme infrastructure",
        "Site of the fully robotised laboratory described by Oost NL for Big Chemistry.",
        val=8, source_url=source,
    )
    _link(links, programme, oost_nl, "is-implemented-by",
          evidence_class="programme_source", source_url=source)
    _link(links, programme, robotics, "integrates",
          evidence_class="programme_source", source_url=source)
    _link(links, programme, electrolytes, "supports-application-area",
          evidence_class="programme_source", source_url=source)
    _link(links, programme, novio, "has-robotised-laboratory-at",
          evidence_class="programme_source", source_url=source)

    # Partners are named by Oost NL as collaborators in the programme ecosystem.
    for ident, name, group in (
        ("organisation:tno", "TNO", "knowledge partner"),
        ("organisation:rvo", "RVO", "public partner"),
        ("organisation:bom", "BOM", "regional development partner"),
        ("organisation:horizon-flevoland", "Horizon Flevoland", "regional development partner"),
        ("organisation:impuls-zeeland", "Impuls Zeeland", "regional development partner"),
        ("organisation:innovationquarter", "InnovationQuarter", "regional development partner"),
        ("organisation:liof", "LIOF", "regional development partner"),
        ("organisation:nom", "NOM", "regional development partner"),
        ("organisation:rom-inwest", "ROM InWest", "regional development partner"),
        ("organisation:rom-utrecht-region", "ROM Utrecht Region", "regional development partner"),
    ):
        partner = _node(
            nodes, ident, name, group,
            "Named by Oost NL as a collaboration partner in the Big Chemistry ecosystem.",
            val=7, source_url=source,
        )
        _link(links, programme, partner, "collaborates-with",
              evidence_class="programme_source", source_url=source)

    # This route makes the proposal context discoverable in ChemField, while
    # retaining a clear boundary between public programme facts and the project
    # context provided by EHMAC/VANELEX.
    vanelex = _node(
        nodes, "project:vanelex", "VANELEX", "VANELEX project context",
        "Proposed data-driven process route for vanadium-electrolyte feedstock from concentrate and residual streams.",
        val=14, aliases=["VANELEX project"], context="user-provided project brief",
    )
    ehmac = _node(
        nodes, "organisation:ehmac-bv", "EHMAC B.V.", "VANELEX project context",
        "Project organisation named in the VANELEX proposal context.",
        val=11, aliases=["EHMAC"], context="user-provided project brief",
    )
    vrfb = _node(
        nodes, "technology:vanadium-redox-flow-battery", "Vanadium redox flow battery", "energy-storage technology",
        "Flow-battery technology in which vanadium electrolyte stores energy through reversible redox couples.",
        val=10, aliases=["VRFB"], context="user-provided project brief",
    )
    electrolyte = _node(
        nodes, "material:vanadium-electrolyte", "Vanadium electrolyte", "energy-storage material",
        "Acidic aqueous electrolyte containing vanadium ions for a vanadium redox flow battery.",
        val=10, aliases=["vanadium electrolyte"], context="user-provided project brief",
    )
    vanadium = _node(
        nodes, "element:V", "Vanadium", "element",
        "Vanadium (V), the redox element used by the VANELEX project-context route.",
        val=9, lab="V",
    )
    kuka = _node(
        nodes, "technology:kuka-robot-cell", "KUKA robot cell", "VANELEX project context",
        "Selected industrial robot category for dosing, sampling and glassware handling; final cell engineering remains to be defined.",
        val=8, aliases=["KUKA"], context="user-provided project brief",
    )
    llm = _node(
        nodes, "capability:llm-orchestration", "LLM orchestration", "VANELEX project context",
        "Translates approved recipes into actions with limits, human review and audit logs.",
        val=8, aliases=["LLM layer"], context="user-provided project brief",
    )
    _link(links, vanelex, programme, "proposed-for-programme",
          evidence_class="project_context_user_provided")
    _link(links, ehmac, vanelex, "develops",
          evidence_class="project_context_user_provided")
    _link(links, vanelex, vrfb, "targets-application",
          evidence_class="project_context_user_provided")
    _link(links, vrfb, electrolyte, "uses-electrolyte",
          evidence_class="project_context_user_provided")
    _link(links, electrolyte, vanadium, "contains-redox-element",
          evidence_class="project_context_user_provided")
    _link(links, vanelex, kuka, "uses-selected-robot-category",
          evidence_class="project_context_user_provided")
    _link(links, vanelex, llm, "uses-for-approved-recipe-orchestration",
          evidence_class="project_context_user_provided")
    _link(links, electrolytes, electrolyte, "includes-material-route",
          evidence_class="project_context_user_provided")

    for ident, name, relation, desc in (
        ("organisation:edwards-engineering", "Edwards Engineering", "integrates-with",
         "Named in the VANELEX project context for robot-cell and process-set-up integration."),
        ("partner:external-icp-laboratory", "External ICP-MS/OES laboratory", "seeks-independent-validation-from",
         "Independent selected-milestone confirmation in the VANELEX validation plan."),
        ("person:s-filatov", "S. Filatov", "includes-LLM-layer-by",
         "Named in the VANELEX project context for the LLM integration layer."),
        ("organisation:slag-bv", "Slag B.V.", "has-commercialisation-path-via",
         "Named in the VANELEX project context for commercialisation."),
    ):
        partner = _node(nodes, ident, name, "VANELEX project context", desc,
                        val=7, context="user-provided project brief")
        _link(links, vanelex, partner, relation,
              evidence_class="project_context_user_provided")


def _add_vanelex_measurement_bridges(nodes: dict[str, dict[str, Any]],
                                     links: list[dict[str, Any]]) -> None:
    """Connect the viscosity-lab route to the VANELEX process route.

    These links deliberately model a proposed measurement and control
    architecture.  They make the graph navigable from ultrasound and dynamic
    viscosity to the vanadium/electrolyte route without representing a deployed
    instrument or a validated electrolyte specification as an accomplished
    fact.  Every new relation is therefore explicitly marked as proposal
    context and carries its validation boundary.
    """
    proposal = "user-provided project brief"
    validation = "Proposed monitoring/control route; requires laboratory validation."

    process = _node(
        nodes, "process:vanadium-leach-extraction", "Vanadium leach & extraction",
        "VANELEX process context",
        "Proposed leach/extraction process route for recovering vanadium-bearing feedstock from concentrate and residual streams.",
        val=11, context=proposal,
    )
    purity = _node(
        nodes, "quality:electrolyte-purity", "Electrolyte-grade purity",
        "VANELEX acceptance criterion",
        "Target purity criterion for material intended for vanadium-electrolyte preparation; acceptance limits require laboratory validation.",
        val=8, context=proposal,
    )
    concentration = _node(
        nodes, "quality:electrolyte-concentration", "Electrolyte concentration",
        "VANELEX acceptance criterion",
        "Target concentration criterion for vanadium electrolyte; final acceptance limits require laboratory validation.",
        val=8, context=proposal,
    )
    ultrasound = _node(
        nodes, "sensor:ultrasound-viscosity", "Ultrasound viscosity signal",
        "VANELEX sensing / control",
        "Proposed non-destructive signal for monitoring a viscosity-related process state; calibration is a laboratory-validation task.",
        val=10, context=proposal,
    )
    sensor_nodes = (
        ("sensor:ph", "pH sensor", "Proposed pH input for real-time process control."),
        ("sensor:temperature", "Temperature sensor", "Proposed temperature input for real-time process control."),
        ("sensor:vanadium-concentration", "Vanadium concentration signal", "Proposed concentration input for real-time process control."),
        ("sensor:redox-potential", "Redox-potential sensor", "Proposed redox-potential input for real-time process control."),
    )
    sensors = [ultrasound]
    for ident, name, desc in sensor_nodes:
        sensors.append(_node(nodes, ident, name, "VANELEX sensing / control", desc,
                             val=8, context=proposal))

    # Use the stable research-code identity when it is present in the source
    # projection.  The public display name is sanitised separately.
    ultrasound_model = "research:cc12579dee0bda37"
    dynamic_viscosity = "concept:dynamic-viscosity"
    vanelex = "project:vanelex"
    electrolyte = "material:vanadium-electrolyte"
    vanadium = "element:V"
    ai = "capability:ai-data-robotics"
    llm = "capability:llm-orchestration"
    kuka = "technology:kuka-robot-cell"

    def bridge(source: str, target: str, relation: str, *,
               uncertainty: str = validation) -> None:
        if source in nodes and target in nodes:
            _link(links, source, target, relation,
                  evidence_class="project_context_user_provided",
                  uncertainty=uncertainty)

    # The two direct edges are intentionally short: a default viscosity focus
    # immediately reveals the VANELEX/electrolyte route rather than leaving it
    # as a disconnected cluster.
    bridge(dynamic_viscosity, vanelex, "is-proposed-control-variable-for")
    bridge(dynamic_viscosity, electrolyte, "is-relevant-flow-property-of")
    bridge(ultrasound_model, ultrasound, "implements-proposed-measurement-route-for")
    bridge(ultrasound, dynamic_viscosity, "measures-proposed-process-signal-for")
    bridge(ultrasound, electrolyte, "can-characterise-in-project-context")
    bridge(ultrasound, vanelex, "is-proposed-for-monitoring-in")

    # Keep the non-visual demonstration in the same navigable measurement
    # route.  Its stable research id is generated from the source ledger, so
    # discover it by its sanitised title rather than hard-coding a hash.
    headless_ids = [
        ident for ident, node in nodes.items()
        if "headless viscosity demonstration" in str(
            node.get("label") or node.get("name") or ""
        ).lower()
    ]
    for headless in headless_ids:
        bridge(headless, ultrasound, "demonstrates-proposed-sensor-route")
        bridge(headless, sensors[1], "cross-checks-proposed-ph-input")
    # The ultrasound and pH channels are complementary process signals; make
    # the relationship explicit so selecting either sensor keeps the other in
    # the same ChemField neighbourhood.
    bridge(ultrasound, sensors[1], "cross-validates-with-proposed-ph-signal")
    bridge(sensors[1], ultrasound, "cross-validates-proposed-ultrasound-signal")

    bridge(vanelex, process, "integrates-process-stage")
    bridge(process, vanadium, "processes-vanadium-bearing-material")
    bridge(process, purity, "is-validated-against")
    bridge(process, concentration, "is-validated-against")
    bridge(purity, electrolyte, "specifies-proposed-quality-for")
    bridge(concentration, electrolyte, "specifies-proposed-quality-for")
    bridge(vanelex, purity, "targets-acceptance-criterion")
    bridge(vanelex, concentration, "targets-acceptance-criterion")

    for sensor in sensors:
        bridge(vanelex, sensor, "uses-proposed-sensor-input")
        bridge(sensor, ai, "provides-proposed-sensor-input-to")
        bridge(sensor, process, "monitors-proposed-process-state-for")
    bridge(ai, llm, "provides-measured-context-to")
    bridge(kuka, process, "automates-proposed-handling-for")


def enrich_chemfield_graph(graph: dict[str, Any]) -> dict[str, Any]:
    """Return an idempotently enriched browser projection.

    This path is intentionally independent of the periodic-table source files:
    it permits an already published ChemField snapshot to receive safe display
    labels and programme/project context without rebuilding its large derived
    chemistry layer.  A new wallet attestation is required after writing the
    resulting payload, because the browser projection has changed.
    """
    nodes = {item["id"]: dict(item) for item in graph.get("nodes", []) if item.get("id")}
    links = [dict(item) for item in graph.get("links", graph.get("edges", []))]
    metadata = dict(graph.get("metadata", {}))
    context = dict(metadata.get("ecosystem_context", {}))
    if context.get("version") not in {"v1", "v2"} or "programme:big-chemistry" not in nodes:
        _add_big_chemistry_ecosystem(nodes, links)
    _add_vanelex_measurement_bridges(nodes, links)
    for node in nodes.values():
        display_value = str(node.get("label") or node.get("name") or "")
        if _is_private_reference(display_value):
            title, description = _research_component_copy(display_value)
            node["label"] = title
            node["name"] = title
            # A filename is still implementation jargon in a public explorer;
            # the title above is the useful visible identity.
            node.pop("lab", None)
            node["desc"] = description
            node["context"] = "Internal implementation provenance is intentionally not published."
            node["public_path_redacted"] = True
        else:
            node.setdefault("label", node.get("name") or node.get("lab") or node["id"])

        # Older enriched snapshots already have the redaction marker and a
        # filename-shaped ``lab`` field.  Remove it on every refresh so the
        # operation remains idempotent and public labels stay descriptive.
        if node.get("public_path_redacted"):
            node.pop("lab", None)

        # Source links are rendered as anchors in the browser.  Do not retain
        # local, file, LAN or non-HTTP references in a public projection.
        if not _is_public_url(node.get("source_url")):
            node.pop("source_url", None)
        if _is_private_reference(node.get("source")):
            node.pop("source", None)
        for key, value in tuple(node.items()):
            if key not in {"label", "name", "lab", "desc", "context"}:
                node[key] = _redact_private_values(value)

    # Existing projections may have been refreshed by more than one publisher.
    # Retain the first complete relation and remove only byte-for-byte duplicates.
    unique_links: dict[str, dict[str, Any]] = {}
    for link in links:
        if not _is_public_url(link.get("source_url")):
            link.pop("source_url", None)
        link = _redact_private_values(link)
        unique_links.setdefault(json.dumps(link, sort_keys=True, separators=(",", ":")), link)
    normalized_links = list(unique_links.values())
    sources: list[str] = []
    hidden_source_seen = False
    for source in metadata.get("sources", []):
        if _is_private_reference(source):
            hidden_source_seen = True
            continue
        if isinstance(source, str) and source not in sources:
            sources.append(source)
    if hidden_source_seen:
        sources.append("Canonical chemistry data (internal provenance withheld from public explorer)")
    if BIG_CHEMISTRY_SOURCE not in sources:
        sources.append(BIG_CHEMISTRY_SOURCE)
    metadata.update({
        "node_count": len(nodes),
        "relation_count": len(normalized_links),
        "satisfies_minimum": len(normalized_links) >= int(metadata.get("minimum_relations", MINIMUM_RELATIONS)),
        "sources": sources,
        "ecosystem_context": {
            "version": "v2",
            "programme_source": BIG_CHEMISTRY_SOURCE,
            "project_context": "VANELEX relations are user-provided proposal context; they do not assert grant award or formal partner acceptance.",
            "measurement_bridge": "Ultrasound, viscosity and sensor-control links are proposed monitoring routes; they require laboratory validation.",
        },
    })
    metadata.pop("wallet_attestation", None)
    return {
        **{key: value for key, value in graph.items() if key not in {"nodes", "links", "edges", "metadata"}},
        "metadata": metadata,
        "nodes": sorted(nodes.values(), key=lambda item: item["id"]),
        "links": normalized_links,
    }


def build_chemfield_graph(*, research_payload: dict[str, Any], elements_path: Path,
                          subatomic_path: Path) -> dict[str, Any]:
    """Create the complete graph from canonical local chemistry sources.

    ``atomic-number`` and electronegativity comparisons are exact ordered
    relations, rather than similarity guesses.  They make periodic trends
    queryable and provide scale without claiming independent observations.
    """
    raw_elements = json.loads(elements_path.read_text(encoding="utf-8"))
    raw_subatomic = json.loads(subatomic_path.read_text(encoding="utf-8"))["elements"]
    source_label = raw_elements.get("_source", str(elements_path))
    source_url = f"local://{elements_path.name}"
    nodes: dict[str, dict[str, Any]] = {}
    links: list[dict[str, Any]] = []

    # Preserve all source-led research nodes and links first.
    for item in research_payload.get("nodes", []):
        nodes[item["id"]] = dict(item)
    links.extend(dict(link) for link in research_payload.get("links", []))

    element_rows = sorted(raw_elements["elements"], key=lambda row: int(row["id"]))
    by_symbol = {row["symbol"]: row for row in element_rows}
    electronegative: list[tuple[float, str]] = []
    for row in element_rows:
        sym, z, name = row["symbol"], int(row["id"]), row["name"]
        sub = raw_subatomic[sym]
        eid = _node(nodes, f"element:{sym}", name, "element",
                    f"{name} ({sym}), atomic number {z}.", val=9,
                    lab=sym, atomic_number=z, source=source_label,
                    **{"def": f"{name} ({sym}), atomic number {z}."})
        group = _node(nodes, f"periodic-group:{row['group']}", f"Periodic group {row['group']}",
                      "periodic classification", "Periodic-table group.")
        period = _node(nodes, f"period:{row['period']}", f"Period {row['period']}",
                       "periodic classification", "Periodic-table period.")
        mass = _node(nodes, f"atomic-mass:{sym}", f"{row['atomicMass']} u", "atomic property",
                     f"Atomic mass recorded for {name}.")
        _link(links, eid, group, "belongs-to-periodic-group", source_url=source_url)
        _link(links, eid, period, "belongs-to-period", source_url=source_url)
        _link(links, eid, mass, "has-atomic-mass", source_url=source_url)
        _link(links, eid, _node(nodes, f"atomic-number:{z}", str(z), "atomic property",
                                f"Atomic number {z}."), "has-atomic-number", source_url=source_url)
        _link(links, eid, _node(nodes, f"neutrons:{sym}", str(sub["neutrons"]), "atomic property",
                                f"Recorded neutron count for {name}."), "has-recorded-neutron-count", source_url=source_url)
        configuration = _node(nodes, f"electron-configuration:{sym}", sub["electronConfiguration"],
                              "electronic structure", f"Electron configuration of {name}.")
        _link(links, eid, configuration, "has-electron-configuration", source_url=f"local://{subatomic_path.name}")
        for shell_number, count in enumerate(sub["electronShells"], start=1):
            shell = _node(nodes, f"electron-shell:{sym}:{shell_number}",
                          f"{sym} shell {shell_number}: {count} electrons", "electronic structure",
                          f"Electron shell {shell_number} of {name} has {count} electrons.")
            _link(links, eid, shell, "has-electron-shell", source_url=f"local://{subatomic_path.name}")
        for state in sub.get("common_oxidation_states", []):
            oxidation = _node(nodes, f"oxidation-state:{sym}:{state}", f"{sym} {state:+d}",
                              "oxidation state", f"Common oxidation state {state:+d} for {name}.")
            _link(links, eid, oxidation, "has-common-oxidation-state", source_url=f"local://{subatomic_path.name}")
        en = sub.get("electronegativity_pauling")
        if en is not None:
            value = float(en)
            electronegative.append((value, sym))
            _link(links, eid, _node(nodes, f"pauling-electronegativity:{sym}", str(value), "atomic property",
                                    f"Pauling electronegativity recorded for {name}."),
                  "has-pauling-electronegativity", source_url=f"local://{subatomic_path.name}")
        for fact_number, fact in enumerate(row.get("facts", []), start=1):
            fact_id = _node(nodes, f"element-fact:{sym}:{fact_number}", fact, "element fact",
                            f"Curated element fact for {name}.")
            _link(links, eid, fact_id, "has-curated-fact", evidence_class="curated_local",
                  source_url=source_url)

    # Every chemistry formula and balanced reaction is already validated by the
    # local parser.  These are the links used by the lab/quest web.
    for formula, (english, dutch) in chemistry.MOLECULES.items():
        molecule = _node(nodes, f"molecule:{formula}", english, "molecule",
                         f"{english} ({formula}); Dutch: {dutch}.", lab=formula,
                         **{"def": f"{english} ({formula})."})
        _link(links, molecule, _node(nodes, f"curriculum-tier:{chemistry.tier_of(formula)}",
                                    chemistry.tier_of(formula) or "ungraded", "curriculum tier",
                                    "MOLGANG curriculum tier."), "has-curriculum-tier",
              evidence_class="local_canonical", source_url="local://molgang.chemistry")
        for sym, count in chemistry.parse_formula(formula).items():
            _link(links, molecule, f"element:{sym}", "contains-element", evidence_class="local_canonical",
                  source_url="local://molgang.chemistry", atom_count=count)
    for reaction_id, entry in chemistry.REACTIONS.items():
        reaction = chemistry.reaction(reaction_id)
        rid = _node(nodes, f"reaction:{reaction_id}", entry["name"], "balanced reaction",
                    entry["equation"], val=7, equation=entry["equation"], reaction_type=entry["type"])
        for coefficient, formula in reaction.reactants:
            _link(links, rid, f"molecule:{formula}" if formula in chemistry.MOLECULES else f"element:{formula}",
                  "has-reactant", evidence_class="local_canonical", source_url="local://molgang.chemistry",
                  coefficient=coefficient)
        for coefficient, formula in reaction.products:
            _link(links, rid, f"molecule:{formula}" if formula in chemistry.MOLECULES else f"element:{formula}",
                  "has-product", evidence_class="local_canonical", source_url="local://molgang.chemistry",
                  coefficient=coefficient)

    # Exact, directed periodic comparisons.  They are deliberately not emitted
    # as semantic similarity: each is mechanically derivable from stored values.
    for index, left in enumerate(element_rows):
        left_id = f"element:{left['symbol']}"
        for right in element_rows[index + 1:]:
            _link(links, left_id, f"element:{right['symbol']}", "has-lower-atomic-number-than",
                  source_url=source_url)
    for index, (left_value, left_sym) in enumerate(sorted(electronegative)):
        for right_value, right_sym in sorted(electronegative)[index + 1:]:
            if left_value < right_value:
                _link(links, f"element:{left_sym}", f"element:{right_sym}",
                      "has-lower-pauling-electronegativity-than", source_url=f"local://{subatomic_path.name}")

    # Join the research island into the chemistry web, particularly silicon and viscosity.
    for node in list(nodes.values()):
        text = f"{node.get('name', '')} {node.get('desc', '')}".casefold()
        if node["id"].startswith("research:") and "silicon" in text:
            _link(links, node["id"], "element:Si", "researches-element", evidence_class="research_fact",
                  source_url=node.get("desc", ""))
        if node["id"].startswith("research:") and "viscosity" in text:
            viscosity = _node(nodes, "concept:dynamic-viscosity", "Dynamic viscosity", "physical property",
                              "Resistance of a fluid to shear flow; SI unit Pa s.")
            _link(links, node["id"], viscosity, "researches-property", evidence_class="research_fact")

    # Source imports predating the display-label contract can still occur in a
    # research payload.  Backfill labels once, at the projection boundary.
    for node in nodes.values():
        node.setdefault("label", node.get("name") or node.get("lab") or node["id"])

    metadata = {
        "minimum_relations": MINIMUM_RELATIONS,
        "relation_count": len(links), "node_count": len(nodes),
        "satisfies_minimum": len(links) >= MINIMUM_RELATIONS,
        "sources": [source_label, f"local://{subatomic_path.name}", "local://molgang.chemistry"],
        "authority_note": "Research links retain source evidence; comparative links are deterministic derived facts.",
    }
    if not metadata["satisfies_minimum"]:
        raise ValueError(f"ChemField has {len(links)} relations; needs {MINIMUM_RELATIONS}")
    return enrich_chemfield_graph({
        "schema": SCHEMA, "name": "ChemField — chemistry, viscosity & research", "metadata": metadata,
        "nodes": sorted(nodes.values(), key=lambda item: item["id"]), "links": links,
    })
