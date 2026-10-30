# CLI and JSON formats

`triangular-mis` is equivalent to `python -m crossing_lattice`. The installed
command works outside the checkout. The [README](../README.md#use-the-tool)
reproduces Figure 1 using the same general commands described here.

## Input graph

```json
{
  "schema_version": 1,
  "problem_kind": "mis",
  "graph": {
    "nodes": ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"],
    "edges": [
      ["0", "1"], ["0", "3"], ["0", "5"], ["0", "6"], ["0", "8"],
      ["1", "5"], ["1", "7"], ["1", "8"], ["1", "9"],
      ["2", "3"], ["2", "6"], ["2", "7"], ["2", "8"],
      ["3", "4"], ["3", "6"], ["3", "8"], ["4", "9"],
      ["5", "6"], ["5", "9"], ["7", "9"], ["8", "9"]
    ]
  }
}
```

`problem_kind: "mis"`, `graph.nodes`, and `graph.edges` are required.
`schema_version: 1` is optional. IDs are nonempty strings or integers;
integers normalize to strings. Nodes and undirected edges are returned in
lexicographic order. Unknown fields, self loops, duplicate edges, duplicate
normalized IDs, and edges with unknown endpoints are rejected.

Every omitted weight is one. Optional `weights` mappings at the root or inside
`graph` may assign existing nodes numeric value 1 only. Boolean, fractional,
nonfinite, string, and non-unit values are rejected. Invalid input returns
CLI exit code 2 before writing a result.

## Compile

```bash
triangular-mis compile examples/paper-figure1.json --optimize --out output/example
```

Input: any graph in the source schema. Output: `source.json` and `mapped.json`.
Compilation does not solve either graph. `source.json` saves the normalized input.
`mapped.json` has `schema_version: 1`, `problem_kind: "mis"`, and these fields:

| JSON path | Contract |
|---|---|
| `graph.nodes` | Unique physical atom IDs as strings. They differ from source IDs. |
| `graph.edges` | Undirected pairs of physical atom IDs. A physical optimizer reads these two arrays. |
| `atoms` | Records with `id`, integer axial coordinates `q`, `r`, and unit `weight`. |
| `mapping` | Complete decoding record: source, algorithm, hashes, chains, and offset. Preserve it when decoding. |

The paper input gives `mapping.physical_atoms: 510` and `mapping.offset: 241`.
Add `--optimize` for deterministic layout reduction, as above. Omitting it
constructs the full compact crossing grid. Both modes accept arbitrary graphs.

## Solve

```bash
triangular-mis solve output/example/mapped.json --solver highs --time-limit 30 --out output/example/physical-solution.json
```

Input: a source graph or complete `mapped.json`. A mapped file is validated and
its physical graph is passed to the optimizer, without source answers or offsets.
Output is written only after an optimum has been established.

| Solver | Dependency and limit | Output |
|---|---|---|
| `reference`, the default | Python standard library; exact exponential search, default cap 80 vertices; override with `--max-vertices N`. | `selected`, `size`, `optimal: true`. |
| `highs` | Install `triangular-mis[solve]`; SciPy/HiGHS, default 30-second solve limit; override with `--time-limit SECONDS`. | The same fields, plus `solver` and `solver_result` with status, objective, upper bound, and MIP gap. |

HiGHS maximizes one binary variable per node subject to the supplied edge
exclusions. A nonoptimal exit, inconsistent witness, or unclosed optimality bound
returns exit code 2 and no solution file. The reference vertex cap is not a
runtime guarantee. `--max-vertices` applies only to the reference backend;
`--time-limit` applies only to HiGHS.

For the paper's physical graph, the result has `size: 245`, objective 245,
upper bound 245, and gap 0. The empty graph is solved directly and produces the
basic three-field solution. See the [SciPy MILP interface](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html)
for the optimizer's status and bound definitions.

## Physical selection

The decoder requires an object with a `selected` array of distinct physical atom
IDs from `mapped.json`'s `graph.nodes`. No edge may join two selected atoms.
An external solver can return only that field. Additional metadata, including
any claimed `optimal` flag, is ignored by decoding.

The `solve` command also records `size`, `optimal`, and solver evidence when
available. These records describe its actual solve; changing an `optimal` flag
on an arbitrary selection does not establish optimality.

## Decode

```bash
triangular-mis decode output/example/mapped.json output/example/physical-solution.json --out output/example/result.json
```

Inputs: the unchanged mapped graph and physical selection. The complete output
for the paper example is:

```json
{
  "selected": ["4", "5", "7", "8"],
  "size": 4,
  "physical_size": 245,
  "offset": 241
}
```

`selected` contains source IDs. `physical_size - offset == size`.
Optimal recovery is guaranteed for a physical MIS. Supported nonoptimal inputs
may decode or be rejected when local witness requirements fail; successful
decoding alone does not certify global optimality.

Add `--trace` for actual core rewrites and full-chain counts. The extra `trace`
object records `schema_version`, profile, rewrites, chains, and logical size.
Each rewrite gives physical/logical selections and its offset. Each chain gives
its source ID, length, baseline, selected logical IDs, count, and selection decision.

## Render

```bash
triangular-mis render examples/paper-figure1.json --selection output/example/result.json --out output/example/source.svg
triangular-mis render output/example/mapped.json --selection output/example/physical-solution.json --hide-labels --out output/example/physical.svg
```

Input can be a source graph, a complete mapped graph, or a native lattice layout.
`--selection` highlights IDs from the appropriate graph. Labels are shown by
default; `--hide-labels` retains hover IDs for dense layouts. Rendering rejects
unknown, repeated, or adjacent selected IDs. It does not solve a graph.

A source graph is drawn on a circle with its declared edges. A physical layout
uses actual coordinates and induced adjacency. A native layout contains optional
`schema_version: 1` and an `atoms` array of `{id, q, r, weight?}` records. IDs are
unique nonempty strings, coordinates are unique integer pairs, and weight is one.
The axial nearest-neighbor metric is `dq*dq + dq*dr + dr*dr == 1`.

## Python API

```python
import json
from pathlib import Path
from crossing_lattice.compiler import compilation_from_dict
from crossing_lattice.decode import decode
from crossing_lattice.highs import solve_mis_highs

folder = Path("output/example")
mapped = json.loads((folder / "mapped.json").read_text())
compiled = compilation_from_dict(mapped["mapping"])
physical = solve_mis_highs(compiled.graph, time_limit=30)
recovered = decode(compiled, physical.selected, with_trace=True)
assert recovered.physical_size - recovered.offset == recovered.size
```

`compile_graph(source)` builds a full compact grid; `optimize(source)` reduces it.
`encode(compiled, source_selection)` lifts a known independent set by adding the
offset. Such a round trip prepares a witness; it does not independently solve
the physical graph. Compilation and decoding have no 80-vertex cap.

## Versions and validation

Compact records use `crossing-grid-v2`; optimized records use
`crossing-grid-optimized`. Existing `crossing-grid-v1` records remain supported.
`compile --profile baseline` reproduces the original 66-step geometry and cannot
be combined with `--optimize`. Mapping records bind the source, algorithm,
cell data, coordinates, chains, and offset. Reloading deterministically recompiles
and compares fields, rejecting stale or modified records.

See [construction and proof](crossing-grid-design.md) for geometry and bounds.
The CLI uses exit code 2 for invalid input, rejected selections, or an uncertified
solve. Commands overwrite their explicitly named outputs on successful runs.
A failing solve does not replace an existing file; a file left by an earlier run
must not be interpreted as a new result after a failed command.

## Verification

```bash
python -m pip install -e ".[dev,solve]"
python tools/certify_gadgets.py --out output/certification.json
python -m pytest
python -m ruff check .
python -m ruff format --check .
python tools/check_provenance.py
python -m build
python tools/check_distribution.py
```

See [gadget certification](gadget-certification.md) and
[any-optimum recovery](any-optimum-certificate.md). The distribution check installs
the wheel into a clean environment without runtime dependencies and exercises
the default CLI outside the checkout. Quick CI runs base tests; manual Full CI
also installs and tests the optional HiGHS backend. Generated outputs stay under
`output/`.
