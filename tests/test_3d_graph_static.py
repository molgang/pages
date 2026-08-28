from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_3d_graph_static_copies_stay_identical() -> None:
    assert (ROOT / "web/knitweb-graph-3d.html").read_text() == (
        ROOT / "php/public/knitweb-graph-3d.html"
    ).read_text()


def test_3d_graph_live_endpoint_is_same_origin_or_operator_configured() -> None:
    html = (ROOT / "web/knitweb-graph-3d.html").read_text()

    assert "MOLGANG_GRAPH_ENDPOINTS" in html
    assert "CHEMFIELD_GRAPH_ENDPOINTS" in html
    assert "ChemField live" in html
    assert "explorer-graph.json" in html
    assert "asserted_fact_count" in html
    assert "function liveFocus" in html
    assert "only focus" not in html  # Dutch UI, no accidental alternate copy
    assert "maxNodes" in html
    assert ".cooldownTicks(70)" in html
    assert "config.js?v=chemfield-focus-3" in html
    assert "fetch(paths[i],{cache:'no-store'})" in html
    assert "String(s==null?'':s).replace" in html
    assert "shrink-focus" in html
    assert "expand-focus" in html
    assert "Decrease range" in html
    assert "if(!LIVE_FULL){loadLive();return;}" in html
    assert "Vergroot bereik" in html
    assert "maxNodes:Math.max(12,Math.min(500" in html
    assert "function edgeEnd(e,key)" in html
    assert "nodes:view.nodes.map(function(n){return Object.assign({},n);})" in html
    assert "Graph.d3ReheatSimulation" in html
    assert "wheelControls.enableZoom=false" in html
    assert "Math.exp(delta*0.0012)" in html
    assert 'id="node-labels"' not in html
    assert "Graph.nodeLabel(function(n){return LABELSON?" in html
    assert 'id="spacing"' in html
    assert "function applySpacing(value)" in html
    assert "Preserve at least one visible relation" in html
    assert "Shift+klik=nieuwe focus" in html
    assert "esc(tr('budget'))+' '+opts.maxNodes" in html
    assert "budget>=300&&+depth.value<4" in html
    assert "https://5mart.ml/molgang/explorer-graph.json" not in html
    assert "key==='source'?e.s:e.t" in html


def test_3d_graph_vr_hint_is_capability_gated() -> None:
    html = (ROOT / "web/knitweb-graph-3d.html").read_text()

    assert "isSessionSupported('immersive-vr')" in html
    assert "hint.style.display=ok?'block':'none'" in html
    assert "btn.style.position='static'" in html
    assert "#vrbtn{top:126px!important;bottom:auto!important;right:10px;left:10px;justify-content:flex-end}" in html
    assert 'id="immersive-lab-link"' in html
