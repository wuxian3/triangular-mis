#import "@preview/cetz:0.4.2"
#set page(width: auto, height: auto, margin: 3pt)
#set text(font: "Times New Roman", size: 9pt)
#show math.equation: set text(font: "STIX Two Math")

#let blue = rgb("0072b2")
#let red = rgb("d55e00")
#let exterior = luma(45%)
#let faded = luma(70%)
#let pattern = ((0, 1),)
#let replacement = ((0, 1), (1, 2), (2, 3))
#let states = ((0, 0), (1, 0), (0, 1), (1, 1))
#let witnesses = ((1,), (0, 2), (1, 3), (0, 3))

#let optimum(n, edges, state) = {
  let best = none
  for mask in range(calc.pow(2, n)) {
    let chosen = range(n).filter(i => calc.rem(calc.quo(mask, calc.pow(2, i)), 2) == 1)
    if ((0 in chosen) != (state.at(0) == 1) or
        (n - 1 in chosen) != (state.at(1) == 1)) { continue }
    if edges.any(e => e.at(0) in chosen and e.at(1) in chosen) { continue }
    best = calc.max(if best == none { 0 } else { best }, chosen.len())
  }
  best
}
// Reduction: drop t if infeasible or some s selecting a proper subset of t is at least as good.
#let reduce(values) = states.enumerate().map(((j, t)) => {
  let v = values.at(j)
  let dominated = states.enumerate().any(((i, s)) => i != j and
    s.at(0) <= t.at(0) and s.at(1) <= t.at(1) and
    values.at(i) != none and v != none and values.at(i) >= v)
  if dominated { none } else { v }
})
#let original-values = states.map(s => optimum(2, pattern, s))
#let replacement-values = states.map(s => optimum(4, replacement, s))
#let original-reduced = reduce(original-values)
#let replacement-reduced = reduce(replacement-values)
// Independently enumerated optima: fixing either endpoint permits two vertices in the path.
#assert(original-values == (0, 1, 1, none))
#assert(replacement-values == (1, 2, 2, 2))
#assert(original-reduced == (0, 1, 1, none))
#assert(replacement-reduced == (1, 2, 2, none))
#for (a, b) in original-reduced.zip(replacement-reduced) {
  assert((a == none and b == none) or b == a + 1)
}
#for (i, chosen) in witnesses.enumerate() {
  assert(not replacement.any(e => e.at(0) in chosen and e.at(1) in chosen))
  assert((0 in chosen) == (states.at(i).at(0) == 1))
  assert((3 in chosen) == (states.at(i).at(1) == 1))
  assert(chosen.len() == replacement-values.at(i))
}

#let node(p, label: none, boundary: false, selected: false, radius: .11, ink: black) = {
  import cetz.draw: *
  circle(p, radius: radius, fill: if selected { ink } else { white }, stroke: (paint: ink, thickness: .7pt))
  if boundary { circle(p, radius: radius + .045, stroke: (paint: ink, thickness: .7pt)) }
  if label != none { content((p.at(0), p.at(1) - radius - .2), label) }
}

#let host(replaced: false) = cetz.canvas({
  import cetz.draw: *
  let ext = (paint: exterior, thickness: .7pt)
  let (b1, b2) = ((.35, .45), (2.45, .45))
  let (x, y) = ((.35, 1.25), (2.45, 1.25))
  rect((.05, -.12), (2.75, .82), stroke: (thickness: .6pt, dash: "dashed"))
  content((1.4, .68), if replaced { $R'$ } else { $R$ })
  line(x, y, stroke: ext)
  line(x, b1, stroke: ext)
  line(y, b2, stroke: ext)
  for (p, l, dx) in ((x, $x$, -.2), (y, $y$, .2)) {
    circle(p, radius: .08, fill: exterior, stroke: none)
    content((p.at(0) + dx, p.at(1)), text(fill: exterior, l))
  }
  line(b1, b2, stroke: .8pt)
  node(b1, label: $b_1$, boundary: true)
  node(b2, label: $b_2$, boundary: true)
  if replaced {
    node((1.05, .45), label: $u$)
    node((1.75, .45), label: $v$)
  }
})

#let arrow = cetz.canvas({
  import cetz.draw: *
  line((0, .45), (.5, .45), stroke: .8pt, mark: (end: (symbol: ">", fill: black)))
  rect((0, -.12), (.5, 1.35), stroke: none)
})

#let conditioned(chosen, ink: blue) = cetz.canvas({
  import cetz.draw: *
  line((0, 0), (1.05, 0), stroke: (paint: if ink == blue { black } else { ink }, thickness: .7pt))
  for i in range(4) {
    node((.35*i, 0), boundary: i in (0, 3), selected: i in chosen, radius: .07,
      ink: if ink == blue { black } else { ink })
    if i in chosen and ink == blue { circle((.35*i, 0), radius: .07, fill: blue, stroke: .7pt) }
  }
})
#let value(v, dropped: false) = if v == none {
  text(fill: if dropped { red } else { black }, $-infinity$)
} else { $#v$ }

#let brace = cetz.canvas({
  import cetz.draw: *
  line((0, .3), (.08, .3), (.08, -.3), (0, -.3), stroke: .6pt)
  content((.13, 0), anchor: "west", $+1$)
})

#grid(columns: (auto, auto), column-gutter: 4pt, row-gutter: 6pt, align: top,
  [(a)],
  grid(columns: 3, column-gutter: 4pt, align: horizon,
    host(), arrow, host(replaced: true)),
  [(b)],
  table(columns: (1.15cm, 1.45cm, 1.45cm, 1.45cm, 1.45cm, .55cm),
    align: center + horizon, inset: (x: 0pt, y: 2.6pt), stroke: none,
    table.hline(end: 5, stroke: .8pt),
    [$bold(s)$], ..states.map(s => [#s.at(0)#s.at(1)]), [],
    table.hline(end: 5, stroke: .5pt),
    [Witness], ..witnesses.enumerate().map(((i, w)) =>
      conditioned(w, ink: if replacement-reduced.at(i) == none { faded } else { blue })), [],
    [$bold(alpha)(R')$], ..replacement-values.map(value), [],
    [$tilde(bold(alpha))(R')$],
      ..replacement-reduced.zip(replacement-values).map(((r, v)) => value(r, dropped: v != none and r == none)),
      table.cell(rowspan: 2, align: left + horizon, brace),
    [$tilde(bold(alpha))(R)$], ..original-reduced.map(value),
    table.hline(end: 5, stroke: .8pt),
  ),
)
