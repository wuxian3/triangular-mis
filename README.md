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

## Compile and recover

```bash
python -m triangular_mis compile examples/triangle.json --out output/triangle
python -m triangular_mis solve examples/triangle.json --out output/source-solution.json
python -m triangular_mis encode output/triangle/mapping.json output/source-solution.json --out output/physical-selection.json
python -m triangular_mis decode output/triangle/mapping.json output/physical-selection.json
```

The triangle compiles to 108 atoms with offset 51; its physical MIS has size 52
and decodes to one source vertex. `compile` emits physical/logical graphs, layout
JSON/SVG and a versioned mapping record. The commands above demonstrate a known
source solution round trip. Supply an external solver's physical selection
directly to `decode` when solving the compiled instance instead.

Compilation does not solve either graph. Decoding guarantees optimal recovery
when its input is a physical MIS; it does not certify supplied global optimality.
The default compact layout uses a 14-step cell pitch and O(n²) output atoms.
Path-3 compiles to 118 atoms (2 CE + 1 CROSS), offset 54 and physical MIS size 56,
which decodes to `a,c`. The previous 66-step layout remains available via
`compile --profile baseline`; existing v1 mapping files still load and decode.
Path-3 and larger outputs exceed the small reference solver's default 80-vertex
cap. Use an external optimizer for those complete physical examples. Compilation
and decoding have no such cap and runtime remains dependency free.

Add `--trace` to `decode` to inspect every core replacement and complete-chain
decision. The trace accompanies the normal recovered result and does not assert
global optimality of an unverified input.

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
