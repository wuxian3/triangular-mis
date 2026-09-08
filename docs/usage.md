# Using the foundation

Run commands from the repository after `python -m pip install -e ".[dev]"`.
The installed `triangular-mis` command is equivalent to `python -m triangular_mis`.

## Input graphs and exact solving

```bash
python -m triangular_mis solve examples/path3.json
```

The JSON result has `size: 2`, `selected: ["a", "c"]`, and `optimal: true`.
`--out output/solution.json` writes the same result to a file. The result solves
the supplied abstract graph, not a gadget encoding of that graph.

Graph input requires `problem_kind: "mis"` and `graph.nodes` / `graph.edges` arrays.
`schema_version: 1` is optional. IDs are nonempty strings or integers; integers
normalize to strings, and duplicates after normalization are invalid. Nodes and
undirected edges are returned in lexicographic order. Empty and singleton graphs
are supported. Unknown fields, self loops, duplicate edges and unknown endpoints fail.

All omitted weights are one. Optional `weights` mappings at the root or inside
`graph` may specify existing nodes with numeric value 1 only; both locations are
validated. Boolean, fractional, nonfinite, string and non-unit values are rejected.

```bash
python -m triangular_mis solve examples/invalid-weight.json
```

This exits 2 with `FAIL: only unit weights (numeric 1) are supported`.
Invalid input is rejected before a result is written. Exact solving defaults to
80 vertices; `--max-vertices N` changes the explicit limit at the caller's discretion.
Search is exponential, and the limit is not a time guarantee.

## Lattice layouts

```bash
python -m triangular_mis render examples/path3-lattice.json --out output/path.svg
python -m triangular_mis demo --out output/demo
```

Layouts contain an `atoms` array of `{id, q, r, weight?}` records and optional
`schema_version: 1`. Coordinates must be integers and unique, IDs must be unique
nonempty strings, and any supplied weight must be one. There is no editable edge
list: adjacency is derived from the six nearest-neighbor steps.

The demo writes `graph.json`, `layout.json`, `solution.json` and `layout.svg`, then
prints `PASS native-lattice demo atoms=3 alpha=2`. It is a native three-site path,
not a run of the future arbitrary-graph compiler. Green sites mark the exact MIS.
Output commands overwrite their explicitly named result files when repeated.

## Python API

```python
from triangular_mis.lattice import induced_graph, rotate, translate
from triangular_mis.solver import solve_mis

sites = {"a": (0, 0), "b": (1, 0), "c": (2, 0)}
graph = induced_graph(sites)
assert solve_mis(graph).selected == ("a", "c")
assert solve_mis(graph, fixed={"b": 1}).selected == ("b",)
assert solve_mis(graph, fixed={"a": 1, "b": 1}) is None
assert rotate((1, 0), 1) == (0, 1)  # one counterclockwise 60-degree turn
assert translate((0, 0), (2, -1)) == (2, -1)
```

Infeasible boundary constraints return `None`; malformed boundary values or unknown
IDs raise `ValueError`. Boundary occupancies must be integer 0/1, not booleans.

## Verification

```bash
python -m pytest
python -m ruff check .
python -m ruff format --check .
python tools/check_provenance.py
python -m build
python tools/check_distribution.py
```

The distribution check creates a temporary venv and installs the wheel with
`--no-index --no-deps`, then invokes the installed CLI from outside the checkout
with Python isolated mode. Quick CI runs tests; manually dispatched Full CI also
checks provenance, formatting and packaging on Linux and Windows.
