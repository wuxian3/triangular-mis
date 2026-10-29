import time

import networkx as nx
import numpy as np
import pytest

from planarization import compaction
from planarization.compiler import fewest_crossings
from planarization.scaffold import scaffold

LINE = ({"a": (0, 0), "b": (2, 0)}, [["a", "b"]], [[(1, 0)]])


def test_expired_deadline_returns_no_partial_drawing():
    result, stats = compaction.separate(LINE, {(0, 1): 0}, {}, time.monotonic() - 1)
    assert result is None and stats["status"] == "time_budget_exhausted"


def test_wire_parity_is_kept():
    # An owned wire needs even length, an ownerless one odd length.
    for owner, parity in ((0, 0), (None, 1)):
        (sites, paths, _), stats = compaction.separate(
            LINE, {(0, 1): owner}, {}, time.monotonic() + 5
        )
        length = sites[paths[0][-1]][0] - sites[paths[0][0]][0]
        assert length % 2 == parity and stats["unit_length"] == length


def test_parity_residues_follow_cycles_and_wires():
    # The triangle a-b-c closes only if L0 == L1 == L2, so an odd wire a-c
    # forces all three lengths odd although the targets are even.
    nodes = ["a", "b", "c"]
    segments = [("a", "b", (1, 0)), ("b", "c", (0, 1)), ("a", "c", (1, 1))]
    paths = [["a", "b", "c"], ["a", "c"]]
    target = np.array([4.0, 4.0, 4.0])
    assert compaction._parity_residues(nodes, segments, {}, paths, [0, 1], target).tolist() == [
        1,
        1,
        1,
    ]
    assert compaction._parity_residues(nodes, segments, {}, paths, [0, 0], target).tolist() == [
        0,
        0,
        0,
    ]
    with pytest.raises(AssertionError, match="inconsistent"):
        compaction._parity_residues(nodes, segments, {}, paths, [1, 0], target)


def test_improve_shortens_a_scaffold():
    relabeled, _ = fewest_crossings(nx.petersen_graph())[0]
    drawing, blocks, _, _, wires, _ = scaffold(relabeled)
    reports = [
        stats
        for _, stats in compaction.improve(
            drawing, wires, blocks, {}, deadline=time.monotonic() + 60
        )
    ]
    assert reports[-1]["final_length"] < reports[-1]["initial_length"]
    assert all(p["solver_status"] in (0, 1) for p in reports[-1]["passes"])
