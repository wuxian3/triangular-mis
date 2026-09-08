# Foundation verification

Local bootstrap validation on 2026-09-08, Windows / Python 3.11.5:

| Command | Result |
| --- | --- |
| `python -m pytest -q` | 44 tests passed |
| `python -m ruff check .` | All checks passed |
| `python -m ruff format --check .` | All Python files formatted |
| `python tools/check_provenance.py` | Six derived/reference target hashes match |
| `python -m build` | sdist and wheel built |
| `python tools/check_distribution.py` | Isolated wheel install and native lattice demo passed |
| `python -m triangular_mis demo --out output/demo` | Three atoms, MIS cardinality 2 |

No `make` command was available on the bootstrap Windows host. The documented
Python commands are the cross-platform equivalents; `make build` is an optional
alias for `python -m build` in this repository.

The solver test compares all 1,100 simple labeled graphs through five vertices to
an independent subset-enumeration oracle, including deterministic optimal witness
selection. Separate tests cover all four-port assignments on a five-cycle,
infeasible pins, graph/weight rejection, induced adjacency, rotation invariance and
CLI success/failure. A read-only independent review additionally checked 500
random graphs and partial boundaries through ten vertices.

The review identified coordinate-translation precision loss and XML-invalid
labels in rendering. Both were reproduced in failing tests, fixed and rechecked.
The regressions include a translation by 10^100, overflowing spans, null/control
characters, surrogates and XML-forbidden code points.

The wheel smoke test creates a fresh temporary virtual environment, installs only
the built wheel with `--no-index --no-deps`, runs the CLI with `-I` outside the
checkout and verifies the exact result and import location. No QudeAnalog source
tree, account or runtime dependency participates.

These results cover the foundation. They do not certify either paper gadget,
physical compilation, general extraction or hardware operation. Those follow-ups
are tracked in [paper-gaps.md](paper-gaps.md). GitHub run status is available in
the repository's [Actions page](https://github.com/wuxian3/triangular-mis/actions).
