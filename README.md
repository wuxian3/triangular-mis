# Triangular MIS

Compile a finite simple graph's maximum independent set (MIS) problem into an
induced triangular-lattice graph with every atom weight equal to one. The fixed
crossing grid provides coordinates, a complete offset ledger, lifting
and recovery of a source MIS from any physical MIS.

The compiler uses the certified 23-atom CROSS with two interface atoms, and the
9-atom CROSS+EDGE. Read [usage and schemas](docs/usage.md), the
[construction and proof](docs/crossing-grid-design.md), and
[remaining research questions](docs/paper-gaps.md).

## Setup

Requires Python 3.11 or newer. Runtime has no third-party dependencies.

```bash
git clone https://github.com/wuxian3/triangular-mis.git
cd triangular-mis
python -m venv .venv
# Activate the environment, then:
python -m pip install -e ".[dev]"
python -m pytest
python -m triangular_mis demo --out output/demo
```

On Windows, replace `python` after environment creation with
`.venv\Scripts\python`. Open `output/demo/layout.svg` to view the native lattice
path and its two selected endpoints.

```bash
python -m triangular_mis solve examples/path3.json
python -m triangular_mis render examples/path3-lattice.json --out output/path.svg
python -m ruff check .
python -m ruff format --check .
python tools/check_provenance.py
python -m build
python tools/check_distribution.py
```

The source graph example has an MIS of size 2: `a,c`. Exact solving is intended for
small validation cases and defaults to an 80-vertex cap. Empty graphs and fixed
boundary occupancies are supported by the Python API.

## Visual Path-3 demo

Run the complete compile → physical MIS solve → decode example and open its
interactive visualization:

```bash
python examples/run_path3_demo.py --open
```

For the Windows checkout used in this project:

```powershell
cd D:\github\triangular-mis
.\.venv\Scripts\python.exe examples\run_path3_demo.py --open
```

**[Open the visualization on this Windows machine](D:/github/triangular-mis/output/path3-demo/index.html)**
· [Generated page relative to this checkout](output/path3-demo/index.html)
· [Example source](examples/run_path3_demo.py)

The script reads `examples/path3.json`, compiles the source path `a-b-c`, and
independently solves the complete physical graph before decoding. Expected result:
**118 atoms, 145 induced edges, physical MIS 56, offset 54, recovered source MIS
`{a,c}` of size 2**. The physical solve receives neither a source solution nor an
encoder witness. This bounded example uses the repository's independent
standard-library verification oracle and needs no extra runtime dependencies.

The offline page provides:

- Source and physical graphs, with switchable MIS highlighting and physical edges.
- Zoom/reset controls; click an atom to inspect its ID, axial coordinates and
  selection status, then zoom around that atom.
- Full chain counts, the equation `56 - 54 = 2`, and expandable decoding traces.
- Links to the generated source, mapping, layout, graph, physical MIS and decoded
  JSON files, plus the selected-atom SVG.

Omit `--open` to generate files without launching a browser. Use
`--out DIRECTORY` to select another output directory. Re-running recomputes the
result and overwrites the named demo files. The default output is
`output/path3-demo/`; open `index.html` directly for later offline demonstrations,
or copy the entire directory to retain the linked JSON/SVG evidence.

The visualization links point to locally generated files. Run the command first
on a new checkout; `output/` is ignored by Git and the HTML is not hosted on GitHub.
See [usage details](docs/usage.md#one-command-visual-demonstration).

## Compile and recover

```bash
python -m triangular_mis compile examples/triangle.json --out output/triangle
python -m triangular_mis solve examples/triangle.json --out output/source-solution.json
python -m triangular_mis encode output/triangle/mapped.json output/source-solution.json --out output/physical-selection.json
python -m triangular_mis decode output/triangle/mapped.json output/physical-selection.json
```

The triangle compiles to 108 atoms with offset 51; its physical MIS has size 52
and decodes to one source vertex. `compile` emits only `source.json` and `mapped.json`. The latter contains the
physical graph, axial atom coordinates, and a versioned decoding record; no
figure is generated. The commands above demonstrate a known
source solution round trip. Supply an external solver's physical selection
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

## License

Code: Apache-2.0; see [LICENSE](LICENSE), [NOTICE](NOTICE) and
[UPSTREAM.md](UPSTREAM.md) for adapted QudeAnalog infrastructure. The private
reference manuscript retains its authors' rights.
