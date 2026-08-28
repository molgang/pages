"""Small, explicit bridge from ChemField publication to the local Gither gate."""
from __future__ import annotations

import sys
from pathlib import Path


def index_chemfield_publisher(repo: Path, output: Path) -> str:
    """Index and verify publisher code; return its content-addressed Gither root."""
    gither_src = Path("/media/knight2/EDS2/projects/radicle-knitweb/gither/src")
    if not gither_src.exists():
        raise RuntimeError("Gither source is unavailable; refusing unindexed ChemField publication")
    if str(gither_src) not in sys.path:
        sys.path.insert(0, str(gither_src))
    from gither.knowledge import index_python_repository, verify_index, write_index

    index = index_python_repository(repo, repo_name="molgang-knitweb", license_name="Apache-2.0")
    errors = verify_index(index)
    if errors:
        raise RuntimeError("Gither CodeAtom verification failed: " + "; ".join(errors))
    write_index(index, output)
    return index["root"]
