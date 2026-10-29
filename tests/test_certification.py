"""Replay the accepted core certificates, including deliberately broken inputs."""

import copy
import importlib
import importlib.util
import json
import subprocess
import sys
from itertools import combinations
from pathlib import Path

import pytest

from crossing_lattice import gadgets

TOOLS = Path(__file__).resolve().parents[1] / "tools"


def certifier():
    previous_path = sys.path[:]
    try:
        sys.path.insert(0, str(TOOLS))
        assert importlib.util.find_spec("certify_gadgets") is not None, (
            "the reproducible gadget certifier is not delivered"
        )
        return importlib.import_module("certify_gadgets")
    finally:
        sys.path[:] = previous_path


def brute_boundary(nodes, edges, pins):
    values = []
    for mask in range(16):
        choices = []
        for size in range(len(nodes) + 1):
            for selected in combinations(nodes, size):
                if any((pin in selected) != bool(mask >> i & 1) for i, pin in enumerate(pins)):
                    continue
                if any(a in selected and b in selected for a, b in edges):
                    continue
                choices.append(selected)
        values.append(max(map(len, choices), default=None))
    return values


def test_conditioned_solver_matches_independently_enumerated_five_cycle():
    module = certifier()
    nodes = ("p1", "p2", "p3", "p4", "a")
    edges = tuple(zip(nodes, nodes[1:] + nodes[:1], strict=True))
    rows = module.boundary_table(nodes, edges)
    assert [row["raw"] for row in rows] == brute_boundary(nodes, edges, module.PINS)
    assert any(row["reduction_status"] == "infeasible" for row in rows)
    for row in rows:
        if row["raw"] is None:
            assert row["witness"] is None
        else:
            selected = row["witness"]
            assert len(selected) == row["raw"]
            assert not any(a in selected and b in selected for a, b in edges)
            assert all(
                (p in selected) == bool(row["mask"] >> i & 1) for i, p in enumerate(module.PINS)
            )


def test_equal_subset_domination_is_distinct_from_infeasibility():
    module = certifier()
    rows = module.boundary_table(
        ("p1", "p2", "p3", "p4", "a", "b"),
        (("p1", "a"), ("a", "p3"), ("p2", "b"), ("b", "p4"), ("p1", "p4")),
    )
    assert rows[1]["raw"] == rows[0]["raw"]
    assert rows[1]["reduction_status"] == "dominated"
    assert 0 in rows[1]["dominated_by"]
    assert rows[1]["witness"] is not None and rows[1]["reduced"] is None
    assert rows[9]["reduction_status"] == "infeasible"
    assert rows[9]["raw"] is None and rows[9]["witness"] is None


@pytest.mark.parametrize("kind,offset", [("X25", 7), ("CE9", 1)])
def test_complete_tensor_and_separately_named_geometry_certificates(kind, offset):
    result = certifier().build_certificate()["gadgets"][kind]
    assert len(result["physical_boundary"]) == len(result["target_boundary"]) == 16
    contract = result["tensor_contract"]
    assert len(contract["allowed_boundaries"]) == 16
    assert {row["offset"] for row in contract["allowed_boundaries"]} == {offset}
    assert set(contract["finite_reduced_offsets"].values()) == {offset}
    assert all(result["geometry"][name]["passed"] for name in ("G1", "G2", "G3", "G4"))
    assert result["geometry"]["ray_extent"] == "all integer steps k >= 1"


def test_target_value_plus_one_is_rejected_even_with_valid_geometry():
    module = certifier()
    result = module.build_certificate()["gadgets"]["X25"]
    changed = copy.deepcopy(result["target_boundary"])
    changed[0]["raw"] += 1
    with pytest.raises(ValueError, match="tensor"):
        module.verify_tensor_contract(result["physical_boundary"], changed, 7)
    assert all(result["geometry"][name]["passed"] for name in ("G1", "G2", "G3", "G4"))


def test_port_permutation_breaks_only_alternation():
    module = certifier()
    record = module.build_certificate()["gadgets"]["X25"]
    sites = dict(gadgets.core("X25"))
    rays = {pin: tuple(ray) for pin, ray in record["geometry"]["rays"].items()}
    sites["p2"], sites["p3"] = sites["p3"], sites["p2"]
    rays["p2"], rays["p3"] = rays["p3"], rays["p2"]
    result = module.geometry_certificate(sites, rays)
    assert not result["G2"]["passed"]
    assert all(result[name]["passed"] for name in ("G1", "G3", "G4"))


def test_inward_ray_fails_corridor_certificate_with_tensor_unchanged():
    module = certifier()
    record = module.build_certificate()["gadgets"]["CE9"]
    rays = {pin: tuple(ray) for pin, ray in record["geometry"]["rays"].items()}
    rays["p1"] = tuple(-v for v in rays["p1"])
    result = module.geometry_certificate(dict(gadgets.core("CE9")), rays)
    assert not result["G4"]["passed"]
    assert result["G4"]["core_conflicts"]
    assert record["tensor_contract"]["passed"]


def test_infinite_ray_check_finds_contact_beyond_any_short_fixture():
    module = certifier()
    geometry = importlib.import_module("_gadget_geometry")
    contact = geometry.ray_pair_violation((0, 0), (1, 0), (20000, -20000), (0, 1))
    assert min(contact["indices"]) >= 19999
    for p, d, q, e, expected in [
        ((0, 0), (1, 0), (100000, 0), (1, 0), True),
        ((0, 0), (1, 0), (100000, 0), (-1, 0), True),
        ((0, 0), (-1, 0), (100000, 0), (1, 0), False),
        ((0, 0), (1, 0), (0, 2), (1, 0), False),
    ]:
        assert (geometry.ray_pair_violation(p, d, q, e) is not None) == expected
    assert module is not None


@pytest.mark.parametrize("bad_ray", [(True, 0), (1.0, 0), (2, 0)])
def test_geometry_rejects_noninteger_or_nonunit_rays(bad_ray):
    module = certifier()
    record = module.build_certificate()["gadgets"]["X25"]
    rays = dict(record["geometry"]["rays"], p1=bad_ray)
    with pytest.raises(ValueError, match="integer triangular unit"):
        module.geometry_certificate(dict(gadgets.core("X25")), rays)


def test_G1_rejects_nonextreme_point_on_hull_edge():
    certifier()
    geometry = importlib.import_module("_gadget_geometry")
    cloud = [(0, 0), (4, 0), (4, 4), (0, 4), (2, 0)]
    assert geometry.strict_support((0, 0), cloud)["passed"]
    assert not geometry.strict_support((2, 0), cloud)["passed"]


def test_cli_is_deterministic_outside_repository_without_production_solver(tmp_path):
    certifier()
    blocker = tmp_path / "sitecustomize.py"
    blocker.write_text(
        "import sys\n"
        "class BlockSolver:\n"
        "    def find_spec(self, fullname, path=None, target=None):\n"
        "        if fullname == 'crossing_lattice.solver':\n"
        "            raise RuntimeError('production solver is forbidden')\n"
        "sys.meta_path.insert(0, BlockSolver())\n",
        encoding="utf-8",
    )
    import os

    env = dict(os.environ, PYTHONPATH=str(tmp_path))
    first, second = tmp_path / "one.json", tmp_path / "two.json"
    for path in (first, second):
        run = subprocess.run(
            [sys.executable, str(TOOLS / "certify_gadgets.py"), "--out", str(path)],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
        )
        assert run.returncode == 0, run.stdout + run.stderr
    assert first.read_bytes() == second.read_bytes()
    assert b"\r\n" not in first.read_bytes()
    assert json.loads(first.read_text())["passed"] is True
