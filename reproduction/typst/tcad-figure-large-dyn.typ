// MPS sweeps of the four source graphs of Supplementary Sec. S5 (34-50 atoms) under the shared
// hardware calibration (simulation/runs/tdvp-bp -> simulation/export_large.py -> data/mis-large.json).
// Printed at \columnwidth as panels (b)-(e) beside tcad-figure-schedule (panel (a)). Columns: Delta_f/Omega_max = 1, 2. Top: violation probability averaged
// over all edges (Eq. S5 of Ref. pan2025encoding), one line per lattice.
// Bottom: decoded MIS probability. Markers: mean over the four graphs; bars: range.
#import "plot-style.typ": *
#show: setup

#let data = json("../data/mis-large.json").dynamics
#let tri-ink = family.cubic.ink
#let deltas = (1.0, 2.0)
#let frame = (1.0, 4.05, .9, 3.3)
#let size = (4.3, 3.8)
#let tx = (calc.log(.3, base: 10), calc.log(4.3, base: 10), true)
#let times = (.4, .8, 1.6, 3.2)
#let tticks = times.map(t => (t, [#t]))
#let dlabel(delta) = if delta == 1 { $Delta_f = Omega_max$ } else { $Delta_f = #int(delta) Omega_max$ }
#let style = (tri: (tri-ink, none, true), kings: (kings-ink, kings-dash, false))

// Mean, minimum and maximum over the four graphs of one lattice at each sweep time.
#let summary(kind, delta, field) = times.map(t => {
  let v = data.filter(c => c.kind == kind and c.delta == delta)
    .map(c => c.points.find(q => q.T == t).at(field))
  (T: t, median: v.sum() / v.len(), low: calc.min(..v), high: calc.max(..v))
})

#let curves(pos, delta, field, floor) = {
  import cetz.draw: *
  for kind in ("kings", "tri") {
    let (ink, dash, filled) = style.at(kind)
    let s = summary(kind, delta, field)
    line(..s.map(q => pos(q.T, q.median)), stroke: stroke-of(ink, dash))
    for q in s { range-mark(pos, q.T, q, floor, "dot", ink, filled) }
  }
}

#let panel(k, delta, row) = cetz.canvas({
  import cetz.draw: *
  rect((0, 0), size, stroke: none)
  if row == 0 {
    let y = (-6, -1, true)
    let pos = axis-map(frame, tx, y)
    axes(frame, tx, y, tticks, decades(-6, -1), xlabel: [Sweep time $T$ ($mu$s)],
      ylabel: if k == 0 [Violation probability] else { none },
      title: [(#"bc".at(k)) #dlabel(delta)])
    curves(pos, delta, "p_v", 1e-6)
  } else {
    let y = (0, 1, false)
    let pos = axis-map(frame, tx, y)
    axes(frame, tx, y, tticks, (0, .25, .5, .75, 1).map(v => (v, [#v])), xlabel: [Sweep time $T$ ($mu$s)],
      ylabel: if k == 0 [Decoded MIS probability] else { none },
      title: [(#"de".at(k)) #dlabel(delta)])
    curves(pos, delta, "P_succ", 0)
  }
})

#block(width: colwidth * 1cm, {
  set align(center)
  legend-row(gap: .25, (
    ("line", (tri-ink, none, "dot", true), [Triangular]),
    ("line", (kings-ink, kings-dash, "dot", false), [King's]),
  ))
  v(1pt)
  grid(columns: 2, column-gutter: 0pt, row-gutter: 2pt,
    ..deltas.enumerate().map(((k, d)) => panel(k, d, 0)),
    ..deltas.enumerate().map(((k, d)) => panel(k, d, 1)))
})
