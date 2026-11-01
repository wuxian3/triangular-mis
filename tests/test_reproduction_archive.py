import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

ARCHIVE = Path(__file__).resolve().parents[1] / "reproduction"
spec = importlib.util.spec_from_file_location("verify_archive", ARCHIVE / "verify_archive.py")
archive = importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive)


def test_archived_results_match_reported_numbers():
    result = archive.verify()
    assert result["passed"]
    assert result["paired_simulation_conditions"] == 32
    assert round(result["geometric_mean_violation_reduction"]["1.0"], 1) == 5.9
    assert round(result["geometric_mean_violation_reduction"]["2.0"], 1) == 12.6


def test_modified_archive_fails_integrity_check(tmp_path):
    manifest = json.loads((ARCHIVE / "manifest.json").read_text())
    first = manifest["files"][0]
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    changed = tmp_path / first["path"]
    changed.parent.mkdir(parents=True)
    changed.write_text("{}")
    with pytest.raises(ValueError, match="hash mismatch"):
        archive.verify(tmp_path)


def test_source_optimum_handles_empty_and_nontrivial_inputs():
    assert archive.source_optimum({"nodes": [], "edges": []}) == 0
    assert archive.source_optimum({"nodes": [{"id": "a"}, {"id": "b"}], "edges": [["a", "b"]]}) == 1


def test_tool_layout_matches_archived_paper_example():
    from crossing_lattice.graph import Graph
    from crossing_lattice.optimization import optimize

    source = Graph.from_dict(
        json.loads((ARCHIVE.parent / "examples/paper-figure1.json").read_text())
    )
    exported = archive.load(ARCHIVE, "mis-figures.json")["maps"]["Example"]["grid"]
    expected = {n["id"]: tuple(n["position"]) for n in exported["nodes"]}
    assert dict(optimize(source).coordinates) == expected


def test_arithmetic_check_rejects_changed_results_even_with_updated_hash(tmp_path):
    shutil.copytree(ARCHIVE, tmp_path / "archive")
    root = tmp_path / "archive"
    data_path = root / "data/mis-large.json"
    data = json.loads(data_path.read_text())
    curve = next(c for c in data["dynamics"] if c["kind"] == "tri")
    curve["points"][0]["p_v"] = 0.9
    data_path.write_text(json.dumps(data))
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    record = next(r for r in manifest["files"] if r["path"] == "data/mis-large.json")
    record["sha256"] = hashlib.sha256(data_path.read_bytes()).hexdigest()
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="violation comparison"):
        archive.verify(root)
