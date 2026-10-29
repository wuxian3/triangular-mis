# Planarization placement (`planarization`)

Certified compilation of unweighted maximum independent set (MIS) problems onto
the triangular lattice with CE9/X25 gadgets, by the planarization mapping.
`planarization.map_graph` returns atom coordinates whose MIS equals the source
MIS plus a certified offset. It also builds the crossing-lattice mapping of
`crossing_lattice` and returns the smaller map, so it never uses more atoms.

```python
from planarization import map_graph
from crossing_lattice.graph import Graph

source = Graph(("0", "1", "2"), (("0", "1"), ("1", "2")))
coordinates, cells, groups, certificate = map_graph(source)
certificate["atoms"], certificate["offset"]
```

## Pipeline

| Stage | Module | What it does |
|---|---|---|
| 1. Topology | `topology.py`, `embedding.py` | Planarize the source with copy trees; crossings become X25/CE9 cores (OGDF edge insertion). |
| 2. Scaffold | `scaffold.py`, `ports.py` | Orthogonal drawing (OGDF), lifted to the lattice; ports and wire parities solved over GF(2). |
| 3. Compaction | `compaction.py` | Shorten every wire with a fixed shape (below). |
| Certify | `verify/` | Rebuild both graphs from coordinates and check every core's boundary tensor and copy tree. |

`compiler.py` ties the stages together, tries a few topologies, and keeps
the smallest certified map, including the full crossing lattice and the crossing-lattice mapping.

### Compaction

The default `method="linear"` uses linear programs to shorten the scaffold,
cycles through lattice-axis pairs until no pass improves it, and preserves
wire parity and gadget geometry. Every returned placement is certified.

The optional `method="milp"` uses a mixed-integer program with lazy separation
constraints, parity relaxation and fixing, and local polishing. Its solves
respect the supplied monotonic `deadline`; this deadline does not bound every
stage of the full pipeline. Benchmark workers enforce a separate hard timeout
and retain the latest complete certified checkpoint.

## Setup

From the **repository root**, install the package with planarization dependencies:
Planarization requires Python 3.12 or newer for its scientific dependencies.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev,planarization]" cmake
source .venv/bin/activate
PYTHON="$PWD/.venv/bin/python" scripts/build_native.sh
.venv/bin/python -m pytest tests/planarization
```

The native build requires CMake and a C++17 compiler. It links the OGDF shipped
with `ogdf-wheel==2025.10`; set `OGDF_DIR` to use another build. The script
builds at most two jobs by default (`CMAKE_BUILD_PARALLEL_LEVEL` overrides this).
`native/PlanRepLight.cpp` is copied from OGDF 2025.10 because the wheel omits it;
its GPL license files are bundled alongside the source. See [NOTICE](../src/planarization/NOTICE).
The build is verified on macOS and Linux; Windows native setup is unverified.

The crossing-lattice implementation supplies `crossing_lattice.optimization`.
There is no dependency on a sibling checkout or an unmerged external branch.
Native executables are built locally and excluded from Git and distributions.
Use the editable source installation above for planarization; its native helpers
are not provided as portable wheels.

The default `python -m pytest` runs crossing-lattice tests. Run
`python -m pytest tests/planarization` explicitly after building the helpers;
run both commands to verify both suites.

## Benchmarks

Run these commands from the repository root with its environment activated.

```bash
# Map random graphs, 120 s each, and compare with the crossing-lattice mapping.
python benchmarks/planarization/benchmark.py run out.json --families cubic reg5 gnp50 --sizes 12 16 20 24 --workers 4
python benchmarks/planarization/benchmark.py exact out.json     # exact MIS offset check, maps up to 2000 atoms
python benchmarks/planarization/benchmark.py summary out.json   # markdown table of medians

# Compaction alone on the scaffold of each graph.
python benchmarks/planarization/compaction.py --families cubic reg5 gnp50 --sizes 12 16 20 24 --seconds 300
```

Families are defined in `benchmarks/planarization/instances.py`: `cubic`, `reg4`–`reg6`,
`gnp25` and `gnp50`, and the planar families `planar3`, `triangulation` and `nearK`.

## Layout

```
src/planarization/     package; native/ holds the OGDF helper sources, bin/ the built helpers
src/planarization/verify/   independent certificate and exact MIS oracle
benchmarks/planarization/  benchmark scripts and instance families
scripts/             native build
tests/planarization/      pytest suite
```

`verify/` is adapted from `tools/` of
[triangular-mis](https://github.com/wuxian3/triangular-mis) (Apache-2.0).
