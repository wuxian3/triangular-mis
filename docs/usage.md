# Using Triangular MIS

Install with `python -m pip install .` from a source checkout.
The installed `triangular-mis` command is equivalent to `python -m crossing_lattice`.
Both work from any directory. Commands using `examples/` assume a source checkout.

## One-command visual demonstration

From a source checkout, run:

```bash
python examples/run_path3_demo.py --open
```

On Windows, use `.venv\Scripts\python.exe` in place of `python` if preferred.
The script also works with a plain Python 3.11+ interpreter: it loads the local
package and independent verification oracle directly, without extra dependencies.
It compiles Path-3, independently solves the entire 118-atom physical graph,
decodes its 56-atom MIS to `{a,c}`, and opens `output/path3-demo/index.html`.
The offline page shows the source and physical graphs, MIS highlighting, zoom,
clickable atom coordinates and complete chain counts. JSON evidence and SVG are
saved alongside the HTML. Omit `--open` to generate only; use `--out DIRECTORY`
to change the destination. Repeated runs overwrite the named demo output files.
This example is deliberately bounded to Path-3, not a general large-graph solver.

## Input graphs and exact solving

```bash
python -m crossing_lattice solve examples/path3.json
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
python -m crossing_lattice solve examples/invalid-weight.json
```

This exits 2 with `FAIL: only unit weights (numeric 1) are supported`.
Invalid input is rejected before a result is written. Exact solving defaults to
80 vertices; `--max-vertices N` changes the explicit limit at the caller's discretion.
Search is exponential, and the limit is not a time guarantee.

## Lattice layouts

```bash
python -m crossing_lattice render examples/path3-lattice.json --out output/path.svg
python -m crossing_lattice demo --out output/demo
```

Layouts contain an `atoms` array of `{id, q, r, weight?}` records and optional
`schema_version: 1`. Coordinates must be integers and unique, IDs must be unique
nonempty strings, and any supplied weight must be one. There is no editable edge
list: adjacency is derived from the six nearest-neighbor steps.

The demo writes `graph.json`, `layout.json`, `solution.json` and `layout.svg`, then
prints `PASS native-lattice demo atoms=3 alpha=2`. It is a native three-site path,
not a run of the arbitrary-graph compiler. Green sites mark the exact MIS.
Output commands overwrite their explicitly named result files when repeated.

## Python API

```python
from crossing_lattice.lattice import induced_graph, rotate, translate
from crossing_lattice.solver import solve_mis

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

## Crossing-grid compilation

```bash
python -m crossing_lattice compile examples/triangle.json --out output/triangle
```

Outputs: `source.json` (the source graph) and `mapped.json` (the physical induced
graph, axial atom coordinates, and the nested `mapping` decoding record).
Compilation does not draw a figure.

Add `--optimize` to reduce a compact layout, or call
`crossing_lattice.optimization.optimize(source)` in Python. Optimized records use
`crossing-grid-optimized` and support the same solve, encode, and decode commands.
Optimization is unavailable with `--profile baseline`. Existing standalone mapping
records remain accepted by encode and decode.

Default cells expose ports at `(0,6),(-6,0),(0,-6),(6,0)`, relative to centers
`(14*j,-14*i)` for `i<j`. Every source pair appears once in canonical source order.
Every physical edge is generated from coordinates and checked against the
expected cell/arm/turn/bridge union.

For n≥2, let X be the number of nonedge pairs and E the number of edges. This
compact geometry has `43*X+33*E+11*n-24` atoms and offset
`19*X+16*E+5*n-12`. The implementation computes the ledger from actual logical
chains. Empty/singleton graphs produce zero/one atom with zero offset.

```python
from crossing_lattice.compiler import compile_graph, compilation_from_dict
from crossing_lattice.decode import encode, decode
from crossing_lattice.graph import Graph

source = Graph(("a", "b", "c"), (("a", "b"), ("a", "c"), ("b", "c")))
compiled = compile_graph(source)
assert len(compiled.graph.nodes) == 108
assert compiled.chain_baseline == 48
assert compiled.gadget_offset == 3 and compiled.offset == 51
physical = encode(compiled, ("a",))
assert len(physical) == 52
assert decode(compiled, physical).selected == ("a",)
reloaded = compilation_from_dict(compiled.to_dict())
```

`compile_graph` does not solve the source or physical graph. `encode` lifts any
source independent set and adds exactly the offset. `decode` applies inverse core
witnesses and counts complete logical chains. Every physical MIS is supported;
nonoptimal inputs may be supported or rejected if a local witness or chain-count
requirement fails. Successfully decoding does not itself certify optimality.

The CLI selection format is an object with `selected`, an array of string IDs.
Additional solver metadata is ignored, including any claimed `optimal` flag.

```bash
python -m crossing_lattice solve examples/triangle.json --out output/source-solution.json
python -m crossing_lattice encode output/triangle/mapped.json output/source-solution.json --out output/physical-selection.json
python -m crossing_lattice decode output/triangle/mapped.json output/physical-selection.json --out output/recovered.json
```

The `encode` step uses a known source selection. For a selection returned by an
external physical optimizer or experiment, supply it directly to `decode`.
The result contains `selected`, `size`, `physical_size` and `offset`; maximum
cardinality is guaranteed conditional on maximum cardinality of the physical input.

### Optional extraction trace

```bash
python -m crossing_lattice decode output/triangle/mapped.json output/physical-selection.json --trace --out output/recovered-with-trace.json
```

The Python equivalent is `decode(compiled, physical, with_trace=True)`. Its
`result.trace` contains frozen `CoreRewrite` and `ChainCount` records generated
inside the actual decoding loop. Without this option the existing four-field
JSON remains `selected`, `size`, `physical_size`, and `offset`.

With the option, an additional `trace` object has `schema_version: 1`, the layout
`profile`, `rewrites`, `chains`, and the final `logical_size`. Each rewrite records
the cell, kind, selected physical/logical vertex IDs, occupied pins before/after,
the two counts and the core offset. Every ID is global to the mapping. Each chain
records its source ID, full length, baseline, selected logical IDs in path order,
selected count, and the source selection decision. The mapping supplies the full
chain ordering and both graphs needed to replay these steps.

For a physical path-3 MIS the trace has logical size 47 after removing core offset
9. Its a/b/c chains have lengths 25/41/27, baselines 12/20/13, and occupancies
13/20/14. Thus `56 - (45 + 9) = 2`, selecting a and c. A trace explains recovery;
it does not certify the supplied sample's global optimality. Supported nonoptimal
samples can also produce a trace, while rejected inputs return no partial trace.

Mapping files are tied to an algorithm version and exact cell-data bytes. Loading
rebuilds the deterministic layout and compares all fields, rejecting modified
offsets, chains and other metadata. To reproduce the old 66-step layout, use
`compile --profile baseline` or `compile_graph(source, profile="baseline")`.
Previously saved `crossing-grid-v1` mappings continue to load with the unchanged
baseline data. New default mappings use `crossing-grid-v2`.

Path-3 has 118 atoms, offset 54 and physical MIS size 56, recovering `a,c`.
The compact two-vertex edge/nonedge instances have 31/41 atoms. Output size is
O(n²); canonical sorting adds logarithmic runtime factors. Path-3 exceeds the
reference solver's default 80-vertex cap; compilation and decoding themselves
have no such limit. Use an external exact optimizer for larger physical graphs.

## Verification

The repository includes the previously local independent checks. They require no
research files from `output/`, upstream checkout, original screenshot or SciPy:

```bash
python tools/certify_gadgets.py --out output/certification.json
python -m pytest -q tests/test_certification.py tests/test_routing_accounting.py tests/test_any_optimum_decode.py tests/test_decode_trace.py
```

See [gadget certification](gadget-certification.md) for raw/reduced/allowed
boundary definitions and exact G1-G4 geometry, and
[any-optimum certificates](any-optimum-certificate.md) for complete symbolic
classes and bounded replay on real compiled fixtures. The tools are source-tree
verification utilities included in the sdist; the runtime wheel stays dependency
free. Generated JSON belongs under `output/` and can be regenerated.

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
