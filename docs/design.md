# Unit-weight triangular MIS: foundation and research boundary

Status update, 2026-09-09: the user authorized gadget digitization, the gadget and
composition checks passed, and the user authorized the complete compiler. See
[crossing-grid-design.md](crossing-grid-design.md) for the implemented compact
and baseline profiles. Reproducible [core certificates](gadget-certification.md)
and the [any-optimum proof and trace replay](any-optimum-certificate.md) now
accompany the compiler and its independent full-physical-graph regression tests.
The following records the original foundation scope; future-work statements below
are historical.

Accepted by the user on 2026-09-08. Repository: `wuxian3/triangular-mis` (private).
The source package and its Git history are independent of QudeLeap/QudeAnalog.

## Objective

The eventual research target is an encoding of any finite simple graph's maximum
independent set (MIS) into an induced subgraph of the triangular lattice, with all
atom weights exactly one. The user's draft proposes two primitives: a 37-site
CROSS for a non-edge pair and a 9-site CROSS+EDGE for an edge pair. Its reported
local offsets are 15 and 1 respectively. These are unverified paper records until
the source data and certification are supplied; see [paper gaps](paper-gaps.md).

## Implemented foundation

| Module | Responsibility | Dependencies |
| --- | --- | --- |
| `graph` | Canonical simple graph input; strict unit weights; independence checks | Standard library |
| `lattice` | Integer axial coordinates, six rotations, translation, induced adjacency | `graph` |
| `solver` | Exact maximum cardinality and deterministic witness, optionally fixed boundary | `graph` |
| `render` | Native lattice SVG with optional independent set highlighting | `graph`, `lattice` |
| `cli` | Read JSON, solve a graph, draw a lattice, emit a known-answer demo | The modules above |

The exact solver is an exponential-time reference tool with a default 80-vertex
cap. This cap is not a promise that every graph below it will solve quickly.
It returns one lexicographically smallest optimal witness; it does not enumerate
all optima or certify gadget composability. The fixed-boundary API is groundwork
for later tensor computation, not a reduced-tensor implementation.

## Future compilation boundary

The logical crossing grid can continue to assign one cell to every unordered pair
of source vertices. Physical routing must be designed for the supplied gadget
ports: the draft CROSS is a track swap with non-square port geometry. Reusing the
old H/V spacing and bridge atoms would not establish correctness.

Future `gadgets`, `layout`, and `decode` modules must independently verify:

- Exactly induced triangular adjacency and unit weights.
- All 16 conditioned boundary values, reduced tensor semantics and extraction witnesses.
- Strict convex-hull external interfaces, alternating channels, outward rays, and clear corridors.
- Global absence of unintended inter-cell edges or coordinate collisions.
- Wire parity and a complete offset ledger, including baseline copy wires and endpoints.
- Extraction of a source MIS from **any** physical MIS, not only a preferred witness.

Empty graphs, singleton graphs, isolated vertices and mixed CROSS/CE layouts are
required future cases. A diagram or matching optimal cardinality alone is not
proof of arbitrary-solution decode correctness.

## Reuse and independence

Only pure infrastructure is adapted from pinned source; see [UPSTREAM.md](../UPSTREAM.md).
No original Git history, workspace changes, dual-species rewards, organization
workflows, Rust workspace, Braket backend or old completion report is imported.
No runtime downloads, API calls, account access or source checkout are needed.

Startup verification compares the exact solver to independent exhaustive subsets
for all 1,100 simple labeled graphs through five vertices, checks boundary
infeasibility, validates geometry against an independent integer distance test,
and exercises CLI success and failure behavior. Packaging is verified by installing
the built wheel into a temporary environment and running it outside the source tree.

## Scope sequence

1. Foundation (this bootstrap): independently installable library, CLI, fixtures and CI.
2. Paper records and independent gadget certification, once supplied by the user.
3. Physical router, offset accounting and decoder with a verified small-graph loop.
4. Layout compression or performance work after measuring the resulting compiler.

Hardware dynamics, quantum advantage claims, a large gadget census and manuscript
rewriting are outside the startup scope. No missing paper artifact blocks step 1.
