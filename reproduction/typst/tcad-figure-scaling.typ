// Atom counts from data/mis-runtime.json and data/mis-baselines.json, one panel per family.
// Markers: medians; bars: range. King's layouts include strip compression.
#import "plot-style.typ": *
#show: setup

#let data = json("../data/mis-runtime.json")
#let baselines = json("../data/mis-baselines.json")
#let frame = (1.05, 8.55, .95, 4.05)
#let size = (colwidth, 4.25)
#let bound-stroke = (paint: luma(65%), thickness: .6pt)
#let pl = method.planarization

// One legend sample, drawn exactly as the series: line, dash and marker.
#let sample(ink, dash, shape, filled, thin: false) = box(baseline: 30%, cetz.canvas(length: 1cm, {
  import cetz.draw: *
  rect((0, -.12), (.62, .12), stroke: none)
  let stroke = if dash == "bound" { bound-stroke } else {
    (paint: ink, thickness: if thin { .65pt } else { lw }, dash: dash)
  }
  line((0, 0), (.62, 0), stroke: stroke)
  if shape != none { marker((.31, 0), shape, ink, filled, size: if thin { .8 } else { 1 }) }
}))

// Thin min–max bars behind the curves; markers may cover very short ranges.
#let range-bar(pos, u, s, ink) = {
  import cetz.draw: *
  line(pos(u, s.low), pos(u, s.high), stroke: .4pt + ink.lighten(35%))
}

// Series: (points, value key, ink, shape, dash, filled). The King's line is drawn first
// and lighter, so that it never hides the markers of our methods.
#let series-of(fam) = {
  let f = family.at(fam)
  let series = (
    (baselines.atoms.at(fam).filter(q => q.n < 1000), "kings", kings-ink, f.shape, kings-dash, false),
    (data.methods.construction.at(fam).points.filter(q => q.n < 1000), "atoms", f.ink, f.shape,
      method.construction.dash, method.construction.filled),
  )
  if fam == "cubic" {
    series.push((data.methods.planarization.cubic.points, "atoms", f.ink, f.shape, pl.dash, pl.filled))
  }
  series
}

#let panel(fam, title) = cetz.canvas({
  import cetz.draw: *
  rect((0, 0), size, stroke: none)
  let pos = axis-map(frame, (.92, 3.08, true), (.8, 6.9, true))
  axes(frame, (.92, 3.08, true), (.8, 6.9, true), decades(1, 3), decades(1, 6),
    xlabel: [Source vertices $n$], ylabel: [Atoms $N$], title: title)
  // Clip the bound to the top of the axis.
  let ntop = calc.log(calc.sqrt(calc.pow(10.0, 6.9) / 21.5), base: 10)
  let ns = range(0, 41).map(k => calc.pow(10.0, .92 + k * (ntop - .92) / 40))
  line(..ns.map(n => pos(n, 21.5 * n * n)), stroke: bound-stroke)
  let series = series-of(fam)
  for (pts, key, ink, shape, dash, filled) in series { for q in pts { range-bar(pos, q.n, q.at(key), ink) } }
  for (pts, key, ink, shape, dash, filled) in series {
    line(..pts.map(q => pos(q.n, q.at(key).median)),
      stroke: (paint: ink, thickness: if key == "kings" { .65pt } else { lw }, dash: dash))
  }
  for (pts, key, ink, shape, dash, filled) in series {
    for q in pts { marker(pos(q.n, q.at(key).median), shape, ink, filled, size: if key == "kings" { .8 } else { 1 }) }
  }
})

#let legend(fam) = {
  let f = family.at(fam)
  let item(glyph, label) = glyph + h(3pt) + text(size: fs, label)
  let items = (item(sample(f.ink, none, f.shape, true), [Crossing lattice]),)
  if fam == "cubic" { items.push(item(sample(f.ink, pl.dash, f.shape, pl.filled), [Planarization])) }
  items.push(item(sample(kings-ink, kings-dash, f.shape, false, thin: true), [Crossing lattice on King's]))
  items.push(item(sample(none, "bound", none, false), [$21.5n^2$]))
  // Two rows, so both legends have the same height.
  let rows = (items.slice(0, 2), items.slice(2))
  align(center, stack(spacing: 3pt, ..rows.map(r => r.join(h(.3cm)))))
}

#let column(fam, title) = block(width: colwidth * 1cm, {
  legend(fam)
  v(-2pt)
  panel(fam, title)
})

#grid(columns: 2, column-gutter: textwidth * 1cm - 2 * colwidth * 1cm - 4pt,
  column("cubic", [(a) Random 3-regular]),
  column("gnp30", [(b) $G(n,0.3)$]),
)
