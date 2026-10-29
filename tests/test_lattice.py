from itertools import combinations

import pytest

from crossing_lattice.lattice import induced_graph, parse_layout, rotate, translate


def test_six_nearest_neighbors_and_second_shell():
    coords = {"o": (0, 0), "far": (1, 1)}
    ring = [(1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)]
    coords.update({str(i): point for i, point in enumerate(ring)})
    graph = induced_graph(coords)
    assert {v if u == "o" else u for u, v in graph.edges if "o" in (u, v)} == set(
        map(str, range(6))
    )
    expected = {
        tuple(sorted((u, v)))
        for u, v in combinations(coords, 2)
        if (
            (coords[u][0] - coords[v][0]) ** 2
            + (coords[u][1] - coords[v][1]) ** 2
            + (coords[u][0] - coords[v][0]) * (coords[u][1] - coords[v][1])
        )
        == 1
    }
    assert set(graph.edges) == expected


def test_rotations_and_translation_preserve_induced_graph():
    coords = {"a": (0, 0), "b": (1, 0), "c": (2, 0), "d": (0, 2)}
    assert rotate((2, -1), 1) == (1, 1)
    assert rotate((2, -1), 6) == (2, -1)
    for turns in range(-6, 7):
        transformed = {
            key: translate(rotate(value, turns), (5, -3)) for key, value in coords.items()
        }
        assert induced_graph(transformed) == induced_graph(coords)


@pytest.mark.parametrize(
    "coords",
    [
        {"a": (0, 0), "b": (0, 0)},
        {"a": (0.0, 0)},
        {"a": (True, 0)},
        {"a": (0, 0, 0)},
        {1: (0, 0)},
    ],
)
def test_invalid_coordinates_rejected(coords):
    with pytest.raises(ValueError):
        induced_graph(coords)


def test_layout_input_and_no_silent_weight_or_edge_override():
    record = {"atoms": [{"id": "a", "q": 0, "r": 0, "weight": 1}]}
    assert parse_layout(record) == {"a": (0, 0)}
    assert induced_graph({}).nodes == ()
    for invalid in [
        {"atoms": [{"id": "a", "q": 0, "r": 0, "weight": 2}]},
        {"atoms": [{"id": "a", "q": 0, "r": 0}] * 2},
        {**record, "edges": []},
    ]:
        with pytest.raises(ValueError):
            parse_layout(invalid)
