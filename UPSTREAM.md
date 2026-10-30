# Upstream provenance

This repository has independent history, packaging and runtime. It selectively
adapts infrastructure from the private QudeLeap/QudeAnalog repository under
Apache-2.0. It is not a GitHub fork and requires no upstream installation or access.

- Source repository: https://github.com/QudeLeap/QudeAnalog
- Fixed source commit: `1adc28a12e69117c1b08d81990d9fbc1f23b5c6d`
- Retrieval method: `git show <commit>:<path>` from existing local Git objects.
- No uncommitted upstream worktree files or upstream history were imported.
- License: upstream `LICENSE` copied verbatim; attribution retained in `NOTICE`.

Paths below share the prefix `experiments/scheme_b_dual_species_mvp/`.

| Source path and symbols | Adaptation target | Changes |
| --- | --- | --- |
| `mis_selector/m5_ab_mis_layout.py`: `_normalize_nodes`, `_normalize_edges`, `_stable_node_id` | `src/crossing_lattice/graph.py` | Independent graph record; strict weights; empty graphs; canonical order; no M5 selector coupling |
| `planar_boolean/triangular_cross_gadget.py`: `TRIANGULAR_DIRECTIONS`, `triangular_adjacency_edges` | `src/crossing_lattice/lattice.py` | Six-neighbor lookup, input validation; no old gadget coordinates or A/B weights |
| `planar_boolean/triangular_gadget_footprints.py`: `_rotate_axial` | `src/crossing_lattice/lattice.py` | Integer turn-count API, standalone transforms |
| `mis_selector/mis_selector_grid.py`: `_build_component_mwis_solver`, `_choose_mwis_branch_vertex`, `_selection_tie_key` | `src/crossing_lattice/solver.py` | Integer cardinality, fixed-boundary validation and infeasibility; size limit; no selector-specific reductions |
| `common/triangular_layout_svg.py`: `render_triangular_atom_layout_svg` | `src/crossing_lattice/render.py` | XML/projection infrastructure; induced edges; neutral atoms; empty layouts; integer-origin normalization; XML text validation |

The new CLI, tests, documentation and tooling are written for this repository.
No upstream fixtures are copied: paths and small graphs used by tests are
hand-checkable mathematical examples. The brute-force oracle is independent of
the adapted solver. No whole upstream module is imported unchanged.

`docs/upstream-manifest.json` records source blob IDs and SHA256 hashes, exact
source symbols, target paths and target hashes. Text hashes normalize CRLF to LF;
the original source hashes use the bytes returned by Git. Run:

```bash
python tools/check_provenance.py
```

When a derived file changes, preserve its source attribution and update its target
hash in the manifest after review. This check detects unrecorded drift; it is not
a substitute for source review or proof of legal ownership.

The private reference manuscript is not included in the source tree or package
distributions. Its SHA256 is retained in `docs/gadget-provenance.json`; neither
installation nor verification requires the manuscript.
Following the user's explicit authorization on 2026-09-09, Figure 5 and the
user's new CROSS image were digitized and independently certified. These derived
coordinates are labeled as such in `docs/gadget-provenance.json`; no missing
supplemental artifact is claimed to have been recovered. Private media is still
excluded from distributions.

The crossing compiler also references Nguyen et al., PRX Quantum 4, 010316 and
QuEraComputing/UnitDiskMapping.jl at commit
`86cb5f0e0963d0fb8af2a269b0da160c8a7fb056` for crossing-lattice architecture and
unweighted reverse-rewrite/copy-line counting. No Julia implementation code is
copied, and no Julia or upstream checkout is required. `compiler.py`, `gadgets.py`
and `decode.py` are independently implemented for the certified triangular cells.
The adapted SVG renderer now optionally hides dense labels while retaining atom
IDs as hover titles; the default rendering behavior is preserved. A new abstract-graph circle view
uses declared graph edges; the CLI can render source graphs and validated mappings
with a supplied selection.

Compact L=6/pitch=14 cells retain the exact core coordinates and IDs from the
baseline; their shorter induced arms and turn are independent constructions.
`cells-compact.json` drives new v2 mappings, while the unchanged `cells.json`
continues to drive v1 mappings. The profile hashes and construction scope are
recorded in `docs/gadget-provenance.json`.
