# Certificate for extraction from every physical optimum

This certificate closes the distinction between equal optimum values and
extraction from **every** physical maximum independent set. It uses a complete
symbolic partition, together with exhaustive local checks and bounded replay on
the current physical router. It does **not** claim to enumerate every physical
optimum of the 118-atom P3 layout.

Run from a clean repository checkout after installing `.[dev]`:

```console
python -m pytest -q tests/test_any_optimum_decode.py
```

The test, its small [fixture ledger](../tests/data/any-optimum-fixtures.json), and
the independent [exact oracle](../tools/_exact_oracle.py) are tracked repository
files. No ignored `output/` report, external solver installation, network access,
or private PDF is needed to replay this certificate.

## Assumptions checked against the emitted graph

Every weight is one. Each physical core has four ordered pins
`(p1,p2,p3,p4)`; its other vertices have no edges to the exterior. Different
cores have disjoint vertices. The logical replacement is
`p1-a-p3` and `p2-b-p4`, with the extra edge `p1-p4` for CE9.
The core offsets are respectively 7 and 1.

After replacement, the ordered source chains partition all logical vertices.
Each chain is a path on an odd number of vertices. Every remaining logical
edge joins even positions of two different chains, and these conflicts match
the original source edges exactly. Positions are numbered from zero.

The fixture replay checks these assumptions independently of the compiler's
validation: it reconstructs every physical edge from
`dq*dq + dq*dr + dr*dr == 1`, checks that only pins contact exterior vertices,
then checks the actual logical path partition and source-conflict correspondence.
The [crossing-grid construction](crossing-grid-design.md) explains why the
router maintains the same assumptions for arbitrary source size and for both
geometry profiles.

## Complete local partition

For a core G with pins P, define

`A_G(s) = max {|I| : I independent in G, I intersect P = s}`,

including the occupied pins in the count. Infeasible states have value minus
infinity. Let `F_G(B) = max_{s subset B} A_G(s)`. The exhaustive local checks give
`F_G(B) = F_L(B) + c` for all 16 allowed pin sets B, where L is the logical core
and c is its offset.

Fix any independent selection X outside the core. Exterior constraints only
forbid adding particular pins or particular combinations of pins; the allowed
family D is downward closed. Consequently

`max_{s in D} A_G(s) = max_{s in D} F_G(s)`.

The corresponding equality for L and the 16 checked identities establish
`alpha(G with exterior) = alpha(L with exterior) + c`. This argument includes
arbitrary exterior graphs and exterior selections; they are not sampled.

Now let U be an arbitrary **global** physical MIS. Put `s = U intersect P`.
Its restriction to G must have size `A_G(s)`: otherwise a better conditional
core selection with the same pins strictly improves U. Also
`A_G(s) = F_G(s)`: a larger selection using a subset of s would preserve every
exterior constraint and again strictly improve U. Thus every possible local
restriction of a global optimum belongs to an eligible class

`C_s = {I independent in G : I intersect P = s, |I| = A_G(s) = F_G(s)}`.

This covers all local possibilities. Selections with size below `A_G(s)` and
conditional maxima with `A_G(s) < F_G(s)` have just been excluded by strict
improvement. Infeasible pin states contain no independent set.

The following table uses **integer masks**: bit 0 denotes p1, bit 1 p2, bit 2 p3,
and bit 3 p4. It does not use the opposite convention of interpreting a printed
pin string as a binary integer.

| Core | All independent sets enumerated | Eligible masks | Eligible conditional maximum sets |
| --- | ---: | --- | ---: |
| CROSS25 | 43,196 | 0 through 15 | 191 |
| CE9 | 52 | 0, 1, 2, 3, 4, 5, 6, 8, 10 | 14 |

For CE9, mask 7 is strictly dominated; masks 9, 11, 12, 13, 14 and 15 are
infeasible. Equal-value domination is retained: it does not exclude an optimum.
The test enumerates all core independent sets once by include/exclude recursion,
so the class membership and multiplicities do not depend on a preferred solver
witness. It also checks the production logical-witness candidates against this
independently enumerated class table.

For each eligible s, the envelope identity supplies an independent logical
witness J with pins contained in s and `|J| = A_G(s)-c`. This one witness is
valid for **every** member of `C_s`: all have the same occupied pins, the same
cardinality, and the same possible contacts with the exterior. The decoder uses
only those observations to choose its witness. Interior degeneracy therefore
requires no further case split. Replacing the core by J preserves the exterior
selection, independence, and the optimum size difference.

## Sequential composition of the classes

Order the cores in the decoder's reverse compilation order. Apply the preceding
lemma to the first core of any physical MIS. The result is a MIS of the hybrid
graph containing one logical core and all other physical cores. This follows
from the value identity, not merely from the feasibility of the new selection.
The next core still satisfies the same interface conditions, so induction applies
until every core is logical. The final selection has size

`|U_logical| = |U_physical| - 7*N_CROSS25 - N_CE9`.

Equivalently, an optimum is classified by its sequence of eligible pin classes
at these stages. Each sequence belongs to the finite product of the 16-state
CROSS25 and 9-state CE9 alphabets. Some sequences are infeasible in a particular
router, but the induction covers all feasible ones; it does not assume that all
products are realizable. Arbitrarily many interior choices or exterior wire
patterns within a class remain covered by the same interface argument.

## Complete chain partition

Consider a chain `W_i = (w_0,...,w_(2k_i))`. An independent set has at most
`k_i+1` vertices. If that upper bound is attained, the selected indices must be
`0,2,...,2k_i`: k_i gaps between k_i+1 selected indices each have size at least
two, and the full available interval has length exactly `2k_i`.

All odd positions form an independent set of size k_i with no exterior
conflicts. Replacing any chain selection of size below k_i by these positions
strictly improves a global selection. Such a deficit cannot occur in a logical
MIS. A selection of size k_i may be alternating or defective; replacing it by
the odd positions preserves size and never adds an occupied even position.

Thus each chain of a logical MIS has exactly one of two count classes:

- count k_i: the source vertex is unselected; every internal pattern is covered;
- count k_i+1: the unique all-even pattern; the source vertex is selected.

The full chains form an independent source set S because every source conflict
joins even positions. With `B = sum(k_i)`, every logical independent set J obeys
`|J| <= B + |S| <= B + alpha(source)`. Conversely, any source independent set
lifts to all-even selected chains and all-odd unselected chains, attaining
`B + |S|`. Therefore

`alpha(logical) = B + alpha(source)`.

For a logical MIS, all these inequalities are equalities. Its extracted S is
a source MIS, including when unselected chains contain nonalternating defects.
The complete physical offset is `B + 7*N_CROSS25 + N_CE9`.

The decoder is deterministic, so the terminal sets
`P_S = {physical optima whose chain-count extraction is S}` are disjoint and
cover **every** physical optimum as S ranges over the source MIS sets. The local
class sequence refines each terminal partition. This is the exhaustive symbolic
partition used here; it is not an assertion that a finite collection of solver
solutions exhausts the physical state space.

The odd-path lemma is additionally calibrated by enumerating every independent
set of P1, P3, ..., P15, including every deficient and defective pattern. The
proof above applies unchanged to the longer actual chains.

## Actual fixture ledger and bounded replay

The tracked ledger binds the current compact algorithm `crossing-grid-v2` to
cell-data SHA-256
`34a835517b1006cbfbe8a456937c8b37906475465fddaaf1a276867ffb7dea86`.
These fixtures use actual emitted physical atoms and their induced edges:

| Fixture | Atoms / edges | Chain lengths | Offset | Source MIS partitions |
| --- | --- | --- | ---: | --- |
| Empty | 0 / 0 | none | 0 | empty set |
| Singleton | 1 / 0 | 1 | 0 | {only} |
| K2 | 31 / 35 | 13, 15 | 14 | {a}, {b} |
| P3 (a-b-c) | 118 / 145 | 25, 41, 27 | 54 | {a,c} |
| K3 | 108 / 123 | 27, 41, 31 | 51 | {a}, {b}, {c} |

For every fixture the test independently enumerates all source independent sets
to obtain its exact optimum and the **complete** list of source MIS partitions.
It first solves the whole physical graph with an independent exact oracle,
without supplying an encoder witness, a source solution or an expected objective.
It then obtains a representative of each of the eight terminal partitions
across the five fixtures by fixing its core pin pattern and independently solving
the actual physical graph again. All wire and core-interior vertices remain free.
Each representative must achieve the unrestricted physical optimum and decode
to the specified source partition. K2 and K3 therefore exercise multiple
different physical optima.

An additional unconstrained-exterior K3 replay fixes one CE core to a singleton
occupied-pin state. This equal-envelope boundary is absent from every canonical
source encoding. The independent physical oracle must still attain the global
optimum, and the trace must show the required pin deletion. This checks the
noncanonical branch in addition to the terminal representatives.

These are bounded implementation regressions. Completeness over untested
physical configurations follows from the exhaustive local classes, sequential
replacement induction and chain proof, not from the number of physical oracle
calls. Baseline/v1 shares the same cores and odd-chain hypotheses, so the proof
also applies to it; this fixture ledger deliberately binds replay to the default
compact router. The separate saved-v1 fixture checks backward compatibility.

## Extraction trace and negative controls

Use `decode(compilation, selection, with_trace=True)` or CLI `decode --trace`.
Every core record contains its identity, old physical selection, new logical
selection, pins before/after and size offset. Every chain record contains its
source ID, ordered selected vertices, length, baseline and extraction decision.
The trace also identifies the geometry profile and final logical size.

The test replays those fields directly: each core restriction must match the
current selection; the replacement must be independent, use a subset of the
old pins, preserve the exterior and have the specified size difference. It
reconstructs every intermediate graph, checks independence after each rewrite,
then checks every chain count and the final source result against the independent
source oracle. All vertex IDs in the trace are complete global atom/logical IDs.

The suite rejects a selection containing both ends of a physical edge, an
unknown atom ID, and a mapping whose entire source-to-chain associations have
been swapped while preserving all chain vertices and the aggregate offset.
The last control exercises `compilation_from_dict`, the validated mapping-input
boundary used by the CLI. Manually constructing an arbitrary `Compilation`
object is not a substitute for loading an untrusted mapping through that boundary.

Trace production and successful extraction do not certify an unknown hardware
sample as globally optimal. The theorem is conditional on a physical MIS;
supported merely feasible samples retain the documented nonoptimal behavior.
