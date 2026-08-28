# Silicon & viscosity research session

`scripts/research_silicon_viscosity.py` runs a bounded, source-led session.
The chat that started it is recorded as task context only; every woven relation
is traceable to a fetched external source snapshot and ledger CID.

Run it once with `--cycles 1`, or start the standard ten-hour session with:

```bash
systemd-run --user --unit=molgang-silicon-viscosity-research \
  --working-directory=/media/knight2/EDS2/projects/molgang-knitweb \
  --setenv=PYTHONPATH=src:/media/knight2/EDS2/projects/radicle-knitweb/pulse/src \
  /usr/bin/python3 scripts/research_silicon_viscosity.py --cycles 10 --interval-seconds 3600
```

Canonical data is in `data/research/`: the JSONL ledger, immutable source
snapshots, ChemField world, NetworkX/browser graph, run history, and an optional
Neo4j retry spool. Each cycle also refreshes Alexander's dedicated GitNexus view
and idempotently writes source-CID facts to its local LightRAG database.

For mandatory publishing set deploy commands outside the repository:

```bash
export KNITWEB_ART_DEPLOY_COMMAND='your-upload-command {artifact}'
export FIVEMART_DEPLOY_COMMAND='your-upload-command {artifact}'
```

The graph is written locally regardless. Missing or failed uploads are preserved
as explicit per-target failures in `latest-run.json`; 5mart.ml does not hide a
knitweb.art failure. Game thresholds remain `game_parameter_unvalidated` until
they have material- and operating-condition-specific calibration evidence.
