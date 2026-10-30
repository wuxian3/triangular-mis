# Triangular MIS

Compile a finite simple graph's maximum independent set (MIS) problem into an
induced triangular-lattice graph with every atom weight equal to one. The fixed
crossing grid provides coordinates, a complete offset ledger, lifting
and recovery of a source MIS from any physical MIS.

The compiler uses the certified 23-atom CROSS with two interface atoms, and the
9-atom CROSS+EDGE. Read [usage and schemas](docs/usage.md) and the
[construction and proof](docs/crossing-grid-design.md).

## Placement implementations

Both placement pipelines live in this repository and use the same certified
gadgets and `crossing_lattice.graph.Graph` input:

| Placement | Location | Entry point | Dependencies |
| --- | --- | --- | --- |
| Crossing-lattice | `src/crossing_lattice/` | `compile_graph(graph)` or CLI `compile`; `optimize(graph)` for smaller layouts | Python standard library |
| Planarization | `src/planarization/` | `planarization.map_graph(graph)` | NetworkX, NumPy, SciPy and locally built OGDF helpers |

Both implementations are included in the same package under `src/`. Install
`triangular-mis[planarization]` to add planarization dependencies; follow the
[native build instructions](docs/planarization.md#setup) for its OGDF helpers.
The base crossing-lattice installation has no third-party runtime dependencies.
Planarization tests and benchmarks live in `tests/planarization/` and
`benchmarks/planarization/`.

## Setup

Crossing-lattice placement requires Python 3.11 or newer and has no third-party
runtime dependencies. Planarization requires Python 3.12 or newer.

```bash
git clone https://github.com/wuxian3/triangular-mis.git
cd triangular-mis
python -m venv .venv
# Activate the environment, then:
python -m pip install .
python -m crossing_lattice demo --out output/demo
```

On Windows, replace `python` after environment creation with
`.venv\Scripts\python`. Open `output/demo/layout.svg` to view the native lattice
path and its two selected endpoints.

```bash
python -m crossing_lattice solve examples/path3.json
python -m crossing_lattice render examples/path3-lattice.json --out output/path.svg
```

The installed `triangular-mis` command also works outside the checkout, using
your own input files. No account, upstream checkout, or private reference file is
needed. The examples and certification tools are included in the source checkout.

The source graph example has an MIS of size 2: `a,c`. Exact solving is intended for
small validation cases and defaults to an 80-vertex cap. Empty graphs and fixed
boundary occupancies are supported by the Python API.

## Reproduce the paper's mapping example

This example regenerates both layouts in Figure 1 from its 10-vertex input graph.
It checks every atom coordinate against the paper and independently solves each
physical MIS with SciPy/HiGHS. Blue dots show a maximum independent set.

![Figure 1 input graph and regenerated triangular-lattice layouts](docs/figures/paper-figure1.png)

For the crossing-lattice result, after the base setup:

```bash
python -m pip install scipy matplotlib
python examples/reproduce_figure1.py
```

After the [planarization setup](docs/planarization.md#setup), add
`--planarization` to regenerate both layouts. The outputs are **510 atoms,
MIS 245 = 4 + 241**, and **343 atoms, MIS 167 = 4 + 163**, respectively.
Open `output/paper-figure1/input-output.png`; JSON coordinates, solver witnesses,
and the crossing-lattice decoding trace are saved beside it. The source MIS is
checked by exhaustive enumeration. Each physical solve has a 30-second limit
and the script fails if optimality or the recorded coordinates are not verified.
This reproduces graph compilation and classical verification. The annealing
results require separate simulation code and data.

## Visual Path-3 demo

Run the complete compile → physical MIS solve → decode example and open its
interactive visualization:

```bash
python examples/run_path3_demo.py --open
```

On Windows, from the repository directory:

```powershell
.\.venv\Scripts\python.exe examples\run_path3_demo.py --open
```

Open the generated `output/path3-demo/index.html` in a browser.
See the [example source](examples/run_path3_demo.py).

The demo independently solves the complete physical graph and decodes its MIS:
**118 atoms, physical MIS 56, offset 54, recovered source MIS `{a,c}`**.
The offline page shows both graphs, selected atoms and decoding traces. It uses
only the standard library. Omit `--open` to generate files without a browser;
`--out DIRECTORY` changes the output directory.
See [usage details](docs/usage.md#one-command-visual-demonstration).

## Compile and recover

```bash
python -m crossing_lattice compile examples/triangle.json --out output/triangle
python -m crossing_lattice solve examples/triangle.json --out output/source-solution.json
python -m crossing_lattice encode output/triangle/mapped.json output/source-solution.json --out output/physical-selection.json
python -m crossing_lattice decode output/triangle/mapped.json output/physical-selection.json
```

The triangle compiles to 108 atoms with offset 51; its physical MIS has size 52
and decodes to one source vertex. `compile` emits only `source.json` and
`mapped.json`. The latter contains the physical graph, axial atom coordinates,
and a versioned decoding record; no figure is generated. The commands above
demonstrate a known source solution round trip. Supply an external solver's physical selection
directly to `decode` when solving the compiled instance instead.

Compilation does not solve either graph. Decoding guarantees optimal recovery
when its input is a physical MIS; it does not certify supplied global optimality.
The default compact layout uses a 14-step cell pitch and O(n²) output atoms.
Path-3 compiles to 118 atoms (2 CE + 1 CROSS), offset 54 and physical MIS size 56,
which decodes to `a,c`. The previous 66-step layout remains available via
`compile --profile baseline`; existing v1 mapping files still load and decode.
Path-3 and larger outputs exceed the small reference solver's default 80-vertex
cap. The Path-3 demo above uses an independent verification oracle for that bounded
case; use an external optimizer for larger physical problems. Compilation and
decoding have no such cap and runtime remains dependency free.

Add `--trace` to `decode` to inspect every core replacement and complete-chain
decision. The trace accompanies the normal recovered result and does not assert
global optimality of an unverified input.

### Optional crossing-grid optimization

Use `compile INPUT --optimize --out DIRECTORY` to reduce the compact layout;
the default compiler and the baseline profile are unchanged. Optimized records
support the same `encode` and `decode` commands.

The optimizer truncates each COPY path to its required interactions and tries
fixed rows and reusable rows. Reuse keeps L-shaped paths: a new row must lie below
all earlier neighbors and cannot overlap a live row. Vertex ordering uses one
deterministic insertion sweep scored by the constructed atom count. Even-width
strip contraction preserves gadget cores and COPY parity; terminal CE cells
use boundary-equivalent induced subgraphs, followed by another strip sweep.
The smaller certified result is returned. These are finite passes, not a solver
or a convergence search; the compact compiler's quadratic atom upper bound is
retained, but no optimal layout or improved worst-case coefficient is claimed.

## Reproduce certification

Install the development dependencies below before running the test commands.

```bash
python tools/certify_gadgets.py --out output/certification.json
python -m pytest -q tests/test_certification.py tests/test_routing_accounting.py tests/test_any_optimum_decode.py tests/test_decode_trace.py
```

These checks use repository inputs and an independent standard-library oracle.
They replay all core boundary values and exact ray geometry, directly solve six
complete compact physical fixtures, and verify the documented complete symbolic
partition underlying any-optimum recovery. Read the
[gadget certificates](docs/gadget-certification.md) and
[any-optimum proof and replay](docs/any-optimum-certificate.md) for scope and bounds.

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
