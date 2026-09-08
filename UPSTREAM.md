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
| `mis_selector/m5_ab_mis_layout.py`: `_normalize_nodes`, `_normalize_edges`, `_stable_node_id` | `src/triangular_mis/graph.py` | Independent graph record; strict weights; empty graphs; canonical order; no M5 selector coupling |
| `planar_boolean/triangular_cross_gadget.py`: `TRIANGULAR_DIRECTIONS`, `triangular_adjacency_edges` | `src/triangular_mis/lattice.py` | Six-neighbor lookup, input validation; no old gadget coordinates or A/B weights |
| `planar_boolean/triangular_gadget_footprints.py`: `_rotate_axial` | `src/triangular_mis/lattice.py` | Integer turn-count API, standalone transforms |
| `mis_selector/mis_selector_grid.py`: `_build_component_mwis_solver`, `_choose_mwis_branch_vertex`, `_selection_tie_key` | `src/triangular_mis/solver.py` | Integer cardinality, fixed-boundary validation and infeasibility; size limit; no selector-specific reductions |
| `common/triangular_layout_svg.py`: `render_triangular_atom_layout_svg` | `src/triangular_mis/render.py` | XML/projection infrastructure; induced edges; neutral atoms; empty layouts; integer-origin normalization; XML text validation |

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

The user-supplied draft is archived in `docs/references/unweighted_triangular.pdf`
for private research continuity. Its SHA256 is in the manifest. It is reference
material, not licensed as project code and not included in package distributions.
No supplemental records are fabricated from its figures.
