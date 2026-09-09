# Reproducible X25 / CE9 core certificates

Run from a source checkout or the extracted source distribution, with Python 3.11+:

```bash
python tools/certify_gadgets.py --out output/certification.json
python -m pytest -q tests/test_certification.py
```

The command needs only the standard library. It reads the packaged coordinates,
never a local research report, screenshot, temporary path or network resource.
It writes a stable UTF-8 JSON certificate with LF newlines, without timestamps,
runtime measurements or machine-specific paths. The output directory is generated
material and remains ignored by Git. Verification failure exits unsuccessfully
before writing a new certificate.

These are the user-approved, figure-derived X25 and CE9 constructions, with core
offsets **7 and 1**. They replace the original issue's dependency on author-supplied
37/9-site machine records and missing supplemental definitions. Neither original
records nor resolution of the paper's CE raw/reduced labeling discrepancy is
claimed. The source and adaptations are recorded in
[gadget-provenance.json](gadget-provenance.json).

## Tensor definitions and independent computation

The pin order is `p1,p2,p3,p4`; integer mask bit `i` names the corresponding pin.
The X25 logical target consists of paths `p1-a-p3` and `p2-b-p4`. CE9 adds the
edge `p1-p4`. The tool states these six-vertex target graphs explicitly.

For each of the 16 masks `s`, `A(s)` is the exact maximum independent-set size
when occupied pins are **exactly** `s`. Selected pins themselves count toward
the size. Every feasible row records an optimal vertex witness, rechecked for
membership, independence, size and exact pin occupation. Infeasible rows use
JSON `null` for both raw value and witness.

A state `s` is dominated when a **proper** occupied-pin subset `t` has
`A(t) >= A(s)`, including equality. The tool records every such subset mask.
`reduction_status` is one of `retained`, `dominated` or `infeasible`. The `reduced`
field is null in the latter two cases, while the raw value, original witness
and explicit status preserve their different meanings. This is a stated
subset-domination convention, not an inferred claim about an unavailable
supplement.

For an allowed pin set `B`, `F(B) = max(A(s): s subset of B)`. Each core's
certificate includes all 16 physical and logical `F` values and checks that
every difference is its core offset. It separately checks equal reduced support
and every finite reduced-entry offset. X25 also satisfies the stronger raw
identity; CE9 does not, and the output records that distinction.

The certifier uses [the independent exact oracle](../tools/_exact_oracle.py),
which reconstructs triangular adjacency from the integer quadratic distance
`dq*dq + dq*dr + dr*dr == 1` and computes constrained MIS witnesses independently
of the production solver. The tests calibrate all 16 fixed states of a five-cycle
against explicit subset enumeration. A subprocess test blocks imports of
`triangular_mis.solver`, runs the command outside the repository directory, and
compares two certificate files byte for byte.

## Geometry scope and exact G1–G4 checks

Both geometry profiles retain identical core coordinates and named pins; the
tool checks this equality and records both packaged data hashes. It chooses a
canonical frame from the finite `6^4` choices of integer unit directions for the
four ordered pins, in lexicographic order, selecting the first frame that passes
all four conditions. The chosen directions and first interfaces are included in JSON.
This deterministic construction needs no new image or manually supplied ray
file. It makes no claim that the chosen frame is the original author's frame.

- **G1:** Each first interface `p_i+r_i` is a strict convex-hull vertex of all
  core atoms plus the four interfaces. A strict supporting linear functional
  and its positive minimum margin certify each interface; a point inside a hull
  edge fails.
- **G2:** Exact integer orientation orders the interfaces cyclically and checks
  that channels `p1-p3` and `p2-p4` alternate.
- **G3:** Each ray has positive Euclidean dot product with its interface's
  displacement from the four-interface centroid. The triangular Gram matrix
  supplies the exact metric; eight times the dot product is an integer margin.
- **G4:** For every integer `k >= 1`, a ray avoids all core atoms and unintended
  core adjacency. Its first atom attaches only to its own pin. Every pair of
  rays avoids collisions and nearest-neighbor contacts for all positive integer
  indices. The checker solves the corresponding two-coordinate equations for
  displacement zero and all six unit displacements. Nonparallel directions use
  exact determinants; parallel primitive directions reduce to `k+l=t` or
  `k-l=t`. There is no ray-length cutoff.

These certificates concern **straight rays of the core**. The routed even arms,
outer cell ports, turns, bridges and complete compiler layouts have separate
induced-adjacency checks described in
[crossing-grid-design.md](crossing-grid-design.md). Canonical core rays need not
coincide with those routed arms, and this tool does not substitute its core-only
geometry check for the full layout checks. The offsets 7/1 exclude arm and copy
path contributions to the complete compiler ledger.

## Failure controls

The tests increase one finite target tensor value by one and require the tensor
contract to fail while geometry remains valid. Swapping two pin labels and their
rays breaks G2 while G1, G3 and G4 remain valid. Reversing a CE9 ray fails G4
without changing its tensor. Additional ray fixtures cover parallel and opposite
directions and a first contact near index 20,000, which short ray sampling would
miss. Missing packaged data or an invalid certificate fails instead of skipping
or fabricating records.

The tool certifies these two accepted concrete cores. Gadget discovery, original
author data recovery, minimum size or area, and manuscript corrections remain
outside this reproducibility task.
