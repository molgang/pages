from pathlib import Path

from molgang.gither_bridge import index_chemfield_publisher


def test_gither_bridge_writes_a_verified_codeatom_index(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "example.py").write_text("def answer():\n    return 42\n", encoding="utf-8")
    root = index_chemfield_publisher(repo, tmp_path / "index")
    assert root.startswith("sha256:")
    assert (tmp_path / "index" / "code-graph.json").exists()
