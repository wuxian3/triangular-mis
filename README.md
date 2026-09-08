# Triangular MIS

Independent research infrastructure for maximum independent set (MIS) on
unit-weight triangular-lattice graphs. The first release provides validated graph
input, integer lattice geometry, exact small-graph solving and SVG/JSON output.

The arbitrary-graph gadget compiler is future work; see [paper gaps](docs/paper-gaps.md).
Read [usage and schemas](docs/usage.md) or the [accepted design](docs/design.md).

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

## License

Code: Apache-2.0; see [LICENSE](LICENSE), [NOTICE](NOTICE) and
[UPSTREAM.md](UPSTREAM.md) for adapted QudeAnalog infrastructure. The private
reference manuscript retains its authors' rights.
