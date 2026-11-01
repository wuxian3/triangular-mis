// Source graphs of Sec. S5 and their two layouts (simulation/large_graphs_figure.py ->
// data/mis-large-graphs.json). Printed at \textwidth. One row per graph: source graph, triangular
// layout, King's layout. Both layouts use one length scale (micrometres at the shared-hardware
// spacings). Filled: one maximum independent set; the filled atoms decode to the filled vertices.
#import "plot-style.typ": *
#show: setup

#let data = json("../data/mis-large-graphs.json")
#let cm-per-um = .074                // cm per micrometre, same for every layout
#let radius = .085                // atom radius (cm)
#let row-height = 3.95
#let source-width = 2.9
#let layout-width = 6.4
#let tri-ink = family.cubic.ink         // as in Fig. hw-dyn

#let layout-panel(layout, ink) = cetz.canvas({
  import cetz.draw: *
  rect((0, 0), (layout-width, row-height), stroke: none)
  let xs = layout.atoms.map(a => a.xy.at(0))
  let ys = layout.atoms.map(a => a.xy.at(1))
  let (cx, cy) = ((calc.max(..xs) + calc.min(..xs)) / 2, (calc.max(..ys) + calc.min(..ys)) / 2)
  let pos(a) = (layout-width / 2 + cm-per-um * (a.xy.at(0) - cx), row-height / 2 + cm-per-um * (a.xy.at(1) - cy))
  for (i, j) in layout.edges {
    line(pos(layout.atoms.at(i)), pos(layout.atoms.at(j)), stroke: .45pt + luma(55%))
  }
  for a in layout.atoms {
    circle(pos(a), radius: radius, fill: if a.selected { ink } else { white }, stroke: .55pt + ink)
  }
})

#let source-panel(row) = cetz.canvas({
  import cetz.draw: *
  rect((0, 0), (source-width, row-height), stroke: none)
  let nodes = (:)
  for v in row.source.nodes { nodes.insert(v.id, v) }
  let r = 1.05                    // Kamada-Kawai coordinates lie in [-1, 1]
  let pos(v) = (source-width / 2 + r * v.xy.at(0), row-height / 2 + r * v.xy.at(1))
  for (a, b) in row.source.edges { line(pos(nodes.at(a)), pos(nodes.at(b)), stroke: .6pt + black) }
  for v in row.source.nodes {
    circle(pos(v), radius: .11, fill: if v.selected { black } else { white }, stroke: .6pt + black)
  }
})

#let head(body) = align(center, text(size: fl, body))

#block(width: textwidth * 1cm, grid(
  columns: (.55cm, source-width * 1cm, 1fr, 1fr),
  row-gutter: .1cm,
  align: horizon,
  [], head[Source graph], head[Triangular lattice], head[King's lattice],
  ..data.rows.enumerate().map(((k, row)) => (
    text(size: fl)[(#str.from-unicode(97 + k))],
    source-panel(row),
    align(center, layout-panel(row.tri, tri-ink)),
    align(center, layout-panel(row.kings, kings-ink)),
  )).flatten(),
))
