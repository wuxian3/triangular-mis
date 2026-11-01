# Triangular MIS

Compile a graph's maximum independent set (MIS) problem into an induced
triangular-lattice graph with unit atom weights. Solve the physical graph and
decode its solution back to source vertex IDs. Each stage is a separate CLI
command with saved JSON inputs and outputs.

## Install

Use Python 3.11 or newer:

```bash
git clone --branch codex/reproduce-paper-example https://github.com/wuxian3/triangular-mis.git
cd triangular-mis
python -m venv .venv
# Activate the environment, then:
python -m pip install ".[solve]"
```

On Windows, use `.venv\Scripts\python.exe` after creating the environment.
The `solve` extra installs SciPy for the optional HiGHS optimizer. Compilation,
decoding, rendering, and the small reference solver use the Python standard library.
The installed `triangular-mis` command works outside the checkout too.

## Use the tool

The following commands accept any graph in the [input JSON format](docs/usage.md#input-graph).
Here we use [the 10-vertex graph from Figure 1](examples/paper-figure1.json) to
check the paper's result with the tool.

The complete input file is:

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

### 1. Compile

Input: `examples/paper-figure1.json`.
Output: `source.json` and `mapped.json` under the requested directory.

```bash
triangular-mis compile examples/paper-figure1.json --optimize --out output/example
```

`mapped.json` contains the physical graph, atom coordinates, and the decoding
record. This input compiles to 510 atoms with MIS offset 241. Compilation does
not solve either graph.

### 2. Solve the physical graph

Input: `mapped.json`'s physical nodes and edges.
Output: `physical-solution.json`, with selected physical atom IDs and solver bounds.

```bash
triangular-mis solve output/example/mapped.json --solver highs --time-limit 30 --out output/example/physical-solution.json
```

HiGHS independently certifies an MIS of size 245, with upper bound 245 and zero
MIP gap. A time-limited or uncertified result fails without writing a solution.
The source answer and offset are not supplied to the optimizer.

### 3. Decode

Inputs: the same `mapped.json` and the solver's `physical-solution.json`.
Output: `result.json`, containing source vertex IDs.

```bash
triangular-mis decode output/example/mapped.json output/example/physical-solution.json --out output/example/result.json
```

The complete result is:

```json
{
  "selected": ["4", "5", "7", "8"],
  "size": 4,
  "physical_size": 245,
  "offset": 241
}
```

The identity is `245 - 241 = 4`. You can supply another physical solver's
selection using the same [JSON contract](docs/usage.md#physical-selection).

### 4. Render the saved results

Render the source graph with the recovered selection, and the compiled layout
with the physical selection:

```bash
triangular-mis render examples/paper-figure1.json --selection output/example/result.json --out output/example/source.svg
triangular-mis render output/example/mapped.json --selection output/example/physical-solution.json --hide-labels --out output/example/physical.svg
```

These previews are outputs of those commands. Green marks selected vertices.

| Source input and recovered MIS | Compiled layout and physical MIS |
|---|---|
| ![Source graph](docs/figures/paper-source.svg) | ![Compiled physical graph](docs/figures/paper-layout.svg) |

### Check the paper result

Solve the small source graph directly as an independent comparison:

```bash
triangular-mis solve examples/paper-figure1.json --out output/example/source-optimum.json
```

It confirms source MIS size 4, equal to the decoded result. All 510 compiled atom
coordinates also match the recorded Figure 1 layout. These are expectations for
this example; the tool accepts other input graphs without paper-specific checks.
The example covers compilation and classical optimization. Annealing results
can be replotted from the [archived exports and figure sources](reproduction/README.md).
Recomputing the original simulations requires their separate program and settings.

## Placement implementations

| Placement | Entry point | Setup |
|---|---|---|
| Crossing lattice | CLI `compile`; `compile_graph(graph)` or `optimize(graph)` | Python standard library |
| Planarization | Python `planarization.map_graph(graph)` | [Scientific dependencies and OGDF helpers](docs/planarization.md#setup) |

Both placements accept `crossing_lattice.graph.Graph`. Planarization requires
Python 3.12 or newer. See [CLI and JSON formats](docs/usage.md),
[construction and proof](docs/crossing-grid-design.md),
[gadget certification](docs/gadget-certification.md), and
[any-optimum recovery](docs/any-optimum-certificate.md).

## Development

From an activated virtual environment in the source checkout:

```bash
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check .
python -m ruff format --check .
python tools/check_provenance.py
python -m build
python tools/check_distribution.py
```

The distribution check installs the built wheel into a temporary environment and
exercises the CLI outside the checkout.

## License

Python code: Apache-2.0. Bundled OGDF native source: GPL version 2 or 3.
See [native attribution](src/planarization/NOTICE), [LICENSE](LICENSE), [NOTICE](NOTICE) and
[UPSTREAM.md](UPSTREAM.md) for adapted QudeAnalog infrastructure. The private
reference manuscript retains its authors' rights.
