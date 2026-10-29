import pytest

from crossing_lattice.graph import Graph


def payload(nodes=None, edges=None, **extra):
    return {
        "problem_kind": "mis",
        "graph": {
            "nodes": ["a", "b"] if nodes is None else nodes,
            "edges": [["a", "b"]] if edges is None else edges,
        },
        **extra,
    }


def test_roundtrip_canonical_graph_and_empty_input():
    graph = Graph.from_dict(payload([2, "a", 1], [[2, 1]]))
    assert graph.nodes == ("1", "2", "a")
    assert graph.edges == (("1", "2"),)
    assert Graph.from_dict(graph.to_dict()) == graph
    assert Graph.from_dict(payload([], [])).nodes == ()


@pytest.mark.parametrize("bad", [0, 2, -1, True, "1", float("nan"), float("inf")])
@pytest.mark.parametrize("location", ["top", "graph"])
def test_nonunit_weights_are_never_ignored(bad, location):
    data = payload()
    (data if location == "top" else data["graph"])["weights"] = {"a": bad}
    with pytest.raises(ValueError, match="unit"):
        Graph.from_dict(data)


def test_unit_weights_accepted_but_unknown_weight_node_rejected():
    assert Graph.from_dict(payload(weights={"a": 1, "b": 1.0})).nodes == ("a", "b")
    with pytest.raises(ValueError, match="unknown"):
        Graph.from_dict(payload(weights={"ghost": 1}))


@pytest.mark.parametrize(
    "nodes,edges",
    [
        (["a", "a"], []),
        ([1, "1"], []),
        ([True], []),
        (["a"], [["a", "a"]]),
        (["a"], [["a", "ghost"]]),
        (["a", "b"], [["a", "b"], ["b", "a"]]),
        (["a"], [["a"]]),
    ],
)
def test_invalid_graph_input_rejected(nodes, edges):
    with pytest.raises(ValueError):
        Graph.from_dict(payload(nodes, edges))


def test_wrong_problem_kind_unknown_fields_and_direct_constructor():
    with pytest.raises(ValueError):
        Graph.from_dict({**payload(), "problem_kind": "mwis"})
    with pytest.raises(ValueError):
        Graph.from_dict({**payload(), "weight": 2})
    with pytest.raises(ValueError):
        Graph(("a",), (("a", "b"),))


def test_independent_set_checks_membership_duplicates_and_edges():
    graph = Graph(("a", "b", "c"), (("a", "b"),))
    assert graph.is_independent(("a", "c"))
    for bad in [("a", "b"), ("ghost",), ("a", "a")]:
        assert not graph.is_independent(bad)
