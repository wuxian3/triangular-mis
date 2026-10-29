# Unit-weight crossing grid

The user authorized the complete compiler on 2026-09-09 after the gadget,
composition and arbitrary-optimum local replacement checks passed. This design
implements that direction using the verified CROSS25 interface and CE9. It is a
construction with two geometry profiles. The user subsequently authorized
footprint compression: `compact` is now the default and the original `baseline`
is retained for exact reproduction of v1 mappings.

## Construction and proof

Order source vertices canonically. Place one cell `(i,j)` for every `i<j`, centered
at `(pitch*j,-pitch*i)` in integer axial coordinates. The cell is CE9 if the source pair
is an edge and CROSS25 otherwise. Every cell exposes north, west, south and east
ports at `(0,L),(-L,0),(0,-L),(L,0)` relative to its center. Its four disjoint
arms contain an even number of edges from the corresponding core pin. Cell data
records the exact core and arm coordinates; physical edges are always induced.

Column j carries source line j on pins p1/p3; row i carries line i on p2/p4.
Successive occupied cells in a row/column have a single bridge atom between their
outer ports. For `0<i<n-1`, the diagonal `(i,i)` contains an induced north-to-east
turn with `2*L-2` edges, attached with the same one-atom bridges. The turn follows
`(0,L)..(0,2),(1,1),(2,0)..(L,0)`. Free line endpoints are outer cell ports.
The empty source produces an empty layout, and a singleton produces one atom.

| Profile | L / pitch | CROSS / CE cell atoms | Turn atoms | Mapping algorithm |
| --- | --- | --- | --- | --- |
| compact (default) | 6 / 14 | 41 / 31 | 11 | crossing-grid-v2 |
| baseline | 32 / 66 | 153 / 135 | 63 | crossing-grid-v1 |

Compression retains exactly the same core coordinates, atom IDs, edges and pin
semantics. It shortens and reroutes the four arms: compact CROSS edge lengths are
`(4,2,4,6)` and CE lengths are `(6,4,6,6)` in p1..p4 order. All are even; their
simultaneous induced graph has only intended edges. The core certification and
the proof below therefore apply to both profiles. This is a verified compact
construction, not a claim of globally minimum area or atom count.

For n>=2, with X nonedge pairs and E edge pairs, compact has
`43*X+33*E+11*n-24` physical atoms and offset `19*X+16*E+5*n-12`.
Baseline has `155*X+137*E+63*n-128` atoms and offset
`75*X+68*E+31*n-64`. These are cross-checks; production derives the ledger from
the emitted logical chains. Path-3 keeps the same two CE / one CROSS network:
490 -> 118 physical atoms and 240 -> 54 offset.

Replace each physical core by its six-vertex logical graph: p1-a-p3 and p2-b-p4,
plus p1-p4 for CE. Each complete source line W_i is therefore an odd-vertex path
P_(2k_i+1); every inter-line conflict touches an even-index vertex (zero based).
Cells, arms, turns and bridges partition the physical layout without shared
vertices between cores. The logical chains partition the logical graph.

In any logical MIS, a line contains k_i or k_i+1 selected vertices: fewer than
k_i can be improved by choosing all its odd positions, which have no inter-line
edges. Achieving k_i+1 uniquely selects all even positions. Consequently the
lines at k_i+1 form a source independent set. Conversely any source independent
set lifts to all-even positions on its selected lines and all-odd positions on
the others. It follows that

`alpha(logical) = sum(k_i) + alpha(source)`.

The certified allowed-boundary core replacements contribute 7 per CROSS25 and
1 per CE9. For arbitrary physical MIS, choose a logical core witness of the
required size using a subset of the currently occupied pins, leaving its exterior
selection unchanged. Repeat for each core. This yields a logical MIS, to which
the chain-count decoder applies. The complete offset is computed from actual
chains, not from an extension heuristic:

`offset = sum((len(W_i)-1)//2) + 7*cross_count + ce_count`.

## Public behavior

- `compile_graph(Graph, profile="compact")` is deterministic, does not solve the source MIS, and
  returns physical coordinates/graph, logical graph, ordered chains, placed core
  records and a split offset ledger.
- `encode(compilation, source_selection)` lifts any source independent set to a
  physical independent set of size `len(source_selection)+offset`.
- `decode(compilation, physical_selection)` checks independence, applies local
  replacements, checks the chain counts and returns an independent source set
  with size `len(physical_selection)-offset`. The optimum guarantee is conditional
  on the supplied physical selection being maximum; decoding does not pretend
  to certify unknown global optimality. Unsupported nonoptimal inputs fail with
  an explanatory error rather than returning a fabricated optimum.
- `decode(..., with_trace=True)` and CLI `decode --trace` additionally record the
  actual local rewrites and per-chain occupancy decisions. Trace records are
  immutable and carry no independent global-optimality claim.
- `compile INPUT --out DIR` writes `source.json` and `mapped.json`; the latter
  contains the physical graph, axial coordinates and versioned mapping record.
  Compilation does not render a figure. `encode MAPPING SELECTION` and
  `decode MAPPING SELECTION` accept this combined record or a standalone mapping.
- Mapping records embed the source and deterministic mapping metadata. Loading
  recompiles and compares the record, rejecting tampering or an incompatible
  algorithm/data version.

`compile --profile baseline` reproduces the previous layout. The baseline
`cells.json` bytes and v1 mapping fields remain unchanged. Loaders select the
profile from the saved algorithm, not the current default; a preserved v1
path-3 mapping and selection form a regression fixture. Mixing a v1 layout with
v2 metadata is rejected.

## Validation and boundaries

Each emitted graph checks exact induced adjacency against the expected union of
core edges, arm paths, bridges and turns. Logical chains must be odd, disjoint,
cover all logical vertices, and have precisely the expected path/conflict edges.
The fixed cells and turns receive separate exhaustive neighboring-cell checks.

Tests cover empty/singleton sources, all labeled source graphs through four
vertices, independent source-set lifting, actual mixed layouts, metadata and input
errors, and core replacement for every optimum-eligible boundary. Research
validation also uses an independent exact optimization implementation on complete
physical instances, and exhausts small logical MIS including defective chain
patterns. Large graph correctness relies on the explicit local certificates and
the general chain proof, not on a few solved examples.

The reproducible certifier and regression suites now live in the repository:
see [gadget certification](gadget-certification.md) and the
[complete any-optimum partition and bounded replay](any-optimum-certificate.md).
The independent verification oracle is separate from the runtime solver; tests
directly solve the six small complete compact physical graphs and inject routing
and metadata faults. Generated evidence can be recreated from a clean source
checkout, without the original local research directories.

Only unit weights and induced triangular adjacency are supported. No upstream
Julia/QudeAnalog installation, network access or account is required at runtime.
The official code is a design reference; its square king-lattice stride and
different unweighted CROSS source graph are not transplanted.

## Sources

- Nguyen et al., [PRX Quantum 4, 010316](https://doi.org/10.1103/PRXQuantum.4.010316),
  crossing-lattice architecture; the article's weighted copy-chain conditions
  are distinct from the unit-weight proof above.
- [UnitDiskMapping.jl](https://github.com/QuEraComputing/UnitDiskMapping.jl/tree/86cb5f0e0963d0fb8af2a269b0da160c8a7fb056),
  inspected at the indicated commit: unweighted reverse rewrites and copy-line
  counting. No implementation source is copied.
- Local private draft Figure 5 and user-supplied CROSS image, digitized and
  independently certified on 2026-09-09; hashes accompany the cell data.
