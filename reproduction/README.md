# Archived paper results

This directory packages the exported numerical results and Typst figure sources
used in the manuscript. Readers can inspect the inputs, recalculate reported
summaries, and regenerate figures. Graph compilation, physical solving, decoding,
and rendering remain separate commands of the general tool; see the
[main walkthrough](../README.md#use-the-tool).

## 1. Check the archived results

From the repository root, using Python 3.11 or newer:

```bash
python reproduction/verify_archive.py --out output/reproduction/summary.json
```

Input: the exported JSON files and `manifest.json`. Output: `summary.json`, with
the actual recalculated values. The checker uses only the Python standard library
and does not call a compiler or simulator.

It checks file hashes, the example's source optimum and atom counts, both scaling
fits, and all 32 paired simulation conditions. The data reproduce the reported
geometric-mean violation reductions of **5.9** and **12.6**. Scaling fits use the
seven plotted median points with `40 <= n <= 632`, fitting `a*n*n + b*n` by
unweighted least squares. This step does not regenerate the exported datasets.

| Paper result | Archived inputs | Recalculated or rendered output |
|---|---|---|
| Figure 1 and construction diagrams | `mis-figures.json`, `mis-figure-plane.json` | Source/layout drawings; 510- and 343-atom example. |
| Figure 9 and structured comparisons | `mis-runtime.json`, `mis-baselines.json`, `mis-structured.json` | Scaling curves, reference counts, and fitted coefficients. |
| Figure 10 and supplementary layouts | `mis-large.json`, `mis-large-graphs.json` | Annealing curves and four source/layout pairs. |

Data paths in this table are relative to `reproduction/data/`.

## 2. Regenerate figures from the data

The snapshot was rendered with **Typst 0.15.1** and imports **CeTZ 0.4.2**
explicitly. The first build may download that pinned Typst package. Matching
typography uses Times New Roman and STIX Two Math. Fonts are not bundled; Typst
reports missing fonts and may substitute them. Data verification is independent
of font availability, and PDF byte identity is not asserted.

The main numerical figures have explicit build commands:

```bash
mkdir -p output/reproduction
typst compile --root reproduction reproduction/typst/tcad-figure-scaling.typ output/reproduction/tcad-figure-scaling.pdf
typst compile --root reproduction reproduction/typst/tcad-figure-schedule.typ output/reproduction/tcad-figure-schedule.pdf
typst compile --root reproduction reproduction/typst/tcad-figure-large-dyn.typ output/reproduction/tcad-figure-large-dyn.pdf
```

Figure 10 places the schedule PDF beside the dynamics PDF. This step reads the
archived observations and does not run a new simulation. Source files visibly
load their input JSON through `json(...)`. The remaining diagrams compile in the
same way. An optional Makefile lists individual commands and input dependencies:

```bash
make -f reproduction/Makefile verify
make -f reproduction/Makefile scaling
make -f reproduction/Makefile dynamics
make -f reproduction/Makefile -j2 figures
```

Outputs go under ignored `output/reproduction/`. The archive contains no generated
PDFs or manuscript source. Copying `reproduction/` alone is sufficient for its
checker and figure compilation.

## 3. Scope and provenance

`manifest.json` records the date, source manuscript commit, hashes of all 26 input
and source files, original file hashes, and the reported quantities checked above.
Absolute workstation paths in five provenance strings were replaced by
reference-only `original-runs/` filenames. Numerical values and array order were
preserved. Those historical run files are not included or required for plotting.

The original per-run benchmark archives, crossing-count fit records, MPS/TDVP
simulation program, and full numerical configuration are not included. The time
step and compared bond dimensions for `chi_check` were not supplied. Saved
short-time checks are preserved without inventing their settings. The unpublished
Liu manuscript and private paper PDF are not bundled or required by the checker.

This snapshot supports **replotting and recalculation from exported results**.
It does not claim to rerun original simulations or regenerate every benchmark
record. Fresh compiler benchmarks are separately available under
[`benchmarks/planarization/`](../benchmarks/planarization/). Their result records
separate standalone planarization from the API's smaller-layout fallback; use
that distinction when comparing methods.
