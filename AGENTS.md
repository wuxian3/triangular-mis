# Agent Notes

This is an independent personal research repository for unit-weight MIS on induced
triangular-lattice graphs. Import the Python package as `crossing_lattice`.

## Scope

- The foundation provides graph validation, lattice geometry, exact small-graph MIS,
  SVG/JSON output and a CLI. The crossing-grid baseline additionally compiles
  arbitrary simple graphs and decodes any physical optimum; see
  docs/crossing-grid-design.md for the precise proof and scope.
- Every vertex weight is implicitly one. Reject non-unit input weights; never
  silently ignore weights or reinstate the upstream A/B detuning assumptions.
- Reconstruct physical adjacency from integer axial coordinates. A drawn edge is
  not evidence of physical adjacency.
- The user authorized digitization of Figure 5 and a new 23-site CROSS image on
  2026-09-09. Those layouts, the 25-site interface and 9-site CE are independently
  certified. Packaged cell data has provenance in docs/gadget-provenance.json;
  do not mislabel digitized coordinates as author-supplied machine records.
- Count the full logical odd-path baseline plus core offsets 7/1. Cell offsets
  (compact 15/12; baseline 71/64) already include arms and must not be counted again.
- Default compact cells use L=6/pitch=14. Preserve the original cells.json bytes
  and crossing-grid-v1 mapping compatibility; baseline uses L=32/pitch=66.
- Decode by local subset-pin rewrites and full chain counts, never one endpoint.
  Do not mark an external selection optimal without solving/certification.
- This repository must install, test and run without a QudeLeap checkout or account.

## Development

```bash
python -m venv .venv
# Activate .venv, then:
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check .
python -m ruff format --check .
python tools/certify_gadgets.py --out output/certification.json
python -m build
python -m crossing_lattice demo --out output/demo
```

On Windows use `.venv\Scripts\python` explicitly when activation is inconvenient.
`make check` and `make build` are optional aliases; the Python commands above are
the portable verification interface. No Rust checks are required for this package.

## CI and Git

- Quick CI tests pull requests; Full CI is manual only. Do not run coverage on PRs.
- Before merging a PR, manually run Full CI against its latest head, and record
  the run URL and validated SHA in the PR. Re-run after any new commit.
- Use `codex/` for working branches. Initial repository bootstrap is on main.
- Preserve LICENSE, NOTICE and UPSTREAM.md when changing adapted source. Keep
  docs/upstream-manifest.json current with target hashes for changed derived files.
- Do not commit virtual environments, generated reports, build outputs or secrets.
- The draft PDF is private reference material with its original authors' rights;
  the code license does not relicense the paper.

## Local skills

`skills/` is the canonical location if project skills are added. None are installed
by bootstrap. Only install after a user request and when `skills/*/SKILL.md` exists.
On a POSIX shell the compatibility commands are:

```bash
mkdir -p ~/.agents/skills
for skill_dir in "$PWD"/skills/*; do
  [ -f "$skill_dir/SKILL.md" ] || continue
  ln -sfn "$skill_dir" ~/.agents/skills/"$(basename "$skill_dir")"
done
mkdir -p ~/.claude
if [ ! -e ~/.claude/skills ]; then
  ln -s ~/.agents/skills ~/.claude/skills
fi
```

Do not overwrite existing skill directories. Use individual links when needed.
