// MOLGANG client config — loaded BEFORE app.js.
//
// The static UI (e.g. https://5mart.ml/molgang/) and the Python API can live on
// different hosts. Plain shared webhosting can serve these files but CANNOT keep
// `molgang serve` running, so the API usually lives on a tiny always-on box
// (Fly.io / Render / a VPS). Point the UI at it here.
//
// Leave MOLGANG_API empty ("") for SAME-ORIGIN — correct when the API is reverse-
// proxied under the same path (e.g. nginx `location /molgang/`), or when you run
// `molgang serve` which serves this UI itself.
//
// Otherwise set the FULL origin of your backend (no trailing slash), e.g.:
//   window.MOLGANG_API = "https://molgang.fly.dev";
// The backend must send CORS headers (molgang serve does, see --cors / always-on).
//
// >>> OWNER: fill this in once the backend is up, then re-upload config.js. <<<
window.MOLGANG_API = "";   // e.g. "https://molgang.fly.dev"

// ── ChemField bootstrap ──────────────────────────────────────────────────────
// ChemField is the canonical name of the live chemistry graph. knitweb.art is
// the intended primary mirror; 5mart and the same-origin snapshot are fallbacks.
// The MOLGANG_* alias remains for older static shells during this migration.
window.MOLGANG_PEERS = [
  { name: "ChemField @ knitweb.art", base: "https://knitweb.art/chemfield" },
  { name: "5mart.ml",    base: "https://5mart.ml/molgang" }
];
window.CHEMFIELD_GRAPH_ENDPOINTS = [
  // Always prefer the local mirror: static hosts may not grant CORS to an alias
  // (for example www.knitweb.art), while this path remains same-origin.
  "explorer-graph.json",
  "https://knitweb.art/chemfield/explorer-graph.json",
  "https://5mart.ml/molgang/explorer-graph.json",
  "molgang/explorer-graph.json"
];
window.CHEMFIELD_MANIFEST_ENDPOINTS = [
  "https://knitweb.art/chemfield/manifest.json",
  "chemfield-manifest.json"
];
window.MOLGANG_GRAPH_ENDPOINTS = window.CHEMFIELD_GRAPH_ENDPOINTS;

// ── Fleet scoreboard (dashboard.html, #131) ──────────────────────────────────
// List the relay API bases the public "Road to 1M" dashboard should union across
// for a cross-region total (dedup by pubkey — a wallet on two relays counts once).
// Each base must serve /api/relay/telemetry with CORS (molgang serve + the PHP
// relay both do). Leave EMPTY to show only this origin's single-scope numbers.
window.MOLGANG_FLEET_RELAYS = [
  // "https://eu.5mart.ml/molgang/api/relay",
  // "https://us.example/molgang/api/relay",
];
