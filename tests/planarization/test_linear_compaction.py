from itertools import pairwise

import networkx as nx

from crossing_lattice.graph import Graph
from planarization import linear_compaction
from planarization.compaction import reduce_shape
from planarization.compiler import fewest_crossings, realize
from planarization.scaffold import scaffold
from planarization.verify import verify_embedding


def compacted(graph):
    relabeled, _ = fewest_crossings(graph)[0]
    drawing, blocks, cells, groups, wires, owners = scaffold(relabeled)
    original = Graph(
        tuple(map(str, relabeled)), tuple((str(a), str(b)) for a, b in relabeled.edges)
    )
    steps = list(linear_compaction.improve(drawing, wires, blocks))
    return drawing, steps, (blocks, cells, groups, wires, owners), original


def test_every_pass_is_shorter_and_certified():
    drawing, steps, parts, original = compacted(nx.petersen_graph())
    lengths = [length for _, length in steps]
    initial = linear_compaction.total_length(*reduce_shape(drawing)[:2])
    assert steps and lengths == sorted(lengths, reverse=True) and lengths[0] < initial
    for result, _ in steps:
        verify_embedding(original, *realize(result, *parts))


def test_wires_keep_their_parity():
    drawing, steps, parts, _ = compacted(nx.petersen_graph())
    initial, paths, _ = reduce_shape(drawing)
    sites = steps[-1][0][0]
    for path in paths:
        before = sum(linear_compaction._length(initial[a], initial[b]) for a, b in pairwise(path))
        after = sum(linear_compaction._length(sites[a], sites[b]) for a, b in pairwise(path))
        assert before % 2 == after % 2


def test_compaction_is_deterministic():
    graph = nx.random_regular_graph(3, 16, seed=1)
    first = compacted(graph)[1]
    second = compacted(graph)[1]
    assert [(r[0], length) for r, length in first] == [(r[0], length) for r, length in second]
