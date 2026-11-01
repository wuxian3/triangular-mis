// Shared style of the data figures in Sec. Experimental Results (scaling, kings, window).
// One visual grammar across the three figures:
//   graph family  -> color and marker shape (3-regular: blue star; G(n,0.3): orange dot);
//   our methods   -> family color; solid line, filled marker = crossing lattice (or best of ours),
//                    dotted, ringed marker = with S1-S5; dashed, open marker = planarization;
//   King's lattice -> gray, open marker, dash-dotted.
// Figures are drawn at their printed width (IEEEtran column 8.85 cm, text 18.1 cm), so every
// label prints at 7-8 pt without scaling.
#import "@preview/cetz:0.4.2"

#let colwidth = 8.85
#let textwidth = 18.1
#let fs = 7.5pt        // tick labels, legend, annotations
#let fl = 8pt          // axis labels and panel titles
#let lw = .7pt         // data lines
#let aw = .5pt         // axes and ticks

#let family = (
  cubic: (ink: rgb("0072b2"), shape: "star", name: [Random 3-regular]),
  gnp30: (ink: rgb("d55e00"), shape: "dot", name: [$G(n,0.3)$]),
)
#let kings-ink = luma(45%)
#let kings-dash = "dash-dotted"
#let method = (
  construction: (dash: none, filled: true, name: [Crossing lattice]),
  optimized: (dash: "dotted", filled: "ring", name: [Crossing lattice + S1--S5]),
  planarization: (dash: "dashed", filled: false, name: [Planarization]),
  ours: (dash: none, filled: true, name: [Ours (best of S1--S5 and planarization)]),
  kings: (dash: kings-dash, filled: false, name: [King's lattice]),
)

#let setup(doc) = {
  set page(width: auto, height: auto, margin: 2pt)
  set text(font: "Times New Roman", size: fl)
  show math.equation: set text(font: "STIX Two Math")
  doc
}

// Marker of a family shape at p. size scales the radius (1 = data marker).
// filled: true (solid), false (open) or "ring" (solid with a white center).
#let marker(p, shape, ink, filled, size: 1) = {
  import cetz.draw: *
  if filled == "ring" {
    marker(p, shape, ink, true, size: size)
    marker(p, shape, white, true, size: size * .36)
    return
  }
  let edge = if filled { none } else { .55pt + ink }
  let paint = if filled { ink } else { white }
  if shape == "star" {
    let r = .085 * size
    let pts = range(10).map(k => {
      let t = calc.pi / 2 + k * calc.pi / 5
      let rr = if calc.even(k) { r } else { r * .45 }
      (p.at(0) + rr * calc.cos(t), p.at(1) + rr * calc.sin(t))
    })
    line(..pts, close: true, fill: paint, stroke: edge)
  } else {
    circle(p, radius: .058 * size, fill: paint, stroke: edge)
  }
}

#let stroke-of(ink, dash) = (paint: ink, thickness: lw, dash: dash)

// Axes box of a panel. frame = (px0, px1, py0, py1) in cm; x and y = (lo, hi, log?).
// axis-map gives the map pos(u, v) from data to canvas; axes draws the left and bottom spines.
#let to-axis(v, (lo, hi, log), (c0, c1)) = {
  let t = if log { (calc.log(v, base: 10) - lo) / (hi - lo) } else { (v - lo) / (hi - lo) }
  c0 + t * (c1 - c0)
}

#let axis-map(frame, x, y) = {
  let (px0, px1, py0, py1) = frame
  (u, v) => (to-axis(u, x, (px0, px1)), to-axis(v, y, (py0, py1)))
}

// Minor ticks 2..9 x 10^k of a log axis (lo, hi, true), inside the range.
#let minor-of((lo, hi, log)) = if not log { () } else {
  range(calc.floor(lo), calc.ceil(hi)).map(e => range(2, 10).map(k => k * calc.pow(10.0, e))).flatten()
    .filter(v => calc.log(v, base: 10) > lo and calc.log(v, base: 10) < hi)
}

// Axes with major ticks, minor ticks on log axes, and faint gridlines at the major ticks.
#let axes(frame, x, y, xticks, yticks, xlabel: none, ylabel: none, title: none, ylabel-dx: .62) = {
  import cetz.draw: *
  let (px0, px1, py0, py1) = frame
  let gridline = .35pt + luma(90%)
  for (v, _) in xticks { let xx = to-axis(v, x, (px0, px1)); if xx > px0 + .01 { line((xx, py0), (xx, py1), stroke: gridline) } }
  for (v, _) in yticks { let yy = to-axis(v, y, (py0, py1)); if yy > py0 + .01 { line((px0, yy), (px1, yy), stroke: gridline) } }
  for v in minor-of(x) { let xx = to-axis(v, x, (px0, px1)); line((xx, py0), (xx, py0 - .04), stroke: .4pt) }
  for v in minor-of(y) { let yy = to-axis(v, y, (py0, py1)); line((px0 - .04, yy), (px0, yy), stroke: .4pt) }
  line((px0, py1), (px0, py0), (px1, py0), stroke: aw)
  for (v, lab) in xticks {
    let xx = to-axis(v, x, (px0, px1))
    line((xx, py0), (xx, py0 - .07), stroke: aw)
    content((xx, py0 - .12), anchor: "north", text(size: fs, lab))
  }
  for (v, lab) in yticks {
    let yy = to-axis(v, y, (py0, py1))
    line((px0 - .07, yy), (px0, yy), stroke: aw)
    if lab != none { content((px0 - .11, yy), anchor: "east", text(size: fs, lab)) }
  }
  if xlabel != none { content(((px0 + px1) / 2, py0 - .5), anchor: "north", text(size: fl, xlabel)) }
  if ylabel != none { content((px0 - ylabel-dx, (py0 + py1) / 2), angle: 90deg, anchor: "south", text(size: fl, ylabel)) }
  if title != none { content((px0, py1 + .22), anchor: "south-west", text(size: fl, title)) }
}

// Decade ticks 10^lo .. 10^hi.
#let decades(lo, hi) = range(int(lo), int(hi) + 1).map(e => (calc.pow(10.0, e), $10^#e$))

// Median marker with a range bar; a bar that leaves the axis is cut there and ends in a caret.
#let range-mark(pos, u, s, floor, shape, ink, filled, dx: 0) = {
  import cetz.draw: *
  let p = pos(u, s.median)
  let p = (p.at(0) + dx, p.at(1))
  let low = calc.max(s.low, floor)
  if s.high > s.low {
    let a = pos(u, low); let b = pos(u, s.high)
    line((a.at(0) + dx, a.at(1)), (b.at(0) + dx, b.at(1)), stroke: .45pt + ink)
  }
  if s.low < floor {
    let a = pos(u, floor)
    line((a.at(0) + dx - .05, a.at(1) + .07), (a.at(0) + dx, a.at(1)), (a.at(0) + dx + .05, a.at(1) + .07), stroke: .45pt + ink)
  }
  marker(p, shape, ink, filled)
}

// Cross marking a run stopped at the time limit.
#let cross(p, ink, r: .065) = {
  import cetz.draw: *
  let (x, y) = p
  line((x - r, y - r), (x + r, y + r), stroke: .7pt + ink)
  line((x - r, y + r), (x + r, y - r), stroke: .7pt + ink)
}

// Legend entries laid out in one row. Each entry: (kind, payload, label) with
// kind "family" (payload: family key), "line" (payload: (ink, dash, shape, filled)),
// "bar" (payload: (fill, stroke)), "bars" (payload: fills), "cross" (payload: ink), "rule" (payload: (ink, dash)).
#let legend-row(entries, gap: .38) = {
  let item(e) = {
    let (kind, payload, label) = e
    let glyph = cetz.canvas(length: 1cm, {
      import cetz.draw: *
      rect((0, -.12), (if kind == "family" { .2 } else { .62 }, .12), stroke: none)
      if kind == "family" {
        let f = family.at(payload)
        marker((.1, 0), f.shape, f.ink, true)
      } else if kind == "line" {
        let (ink, dash, shape, filled) = payload
        line((0, 0), (.62, 0), stroke: stroke-of(ink, dash))
        if shape != none { marker((.31, 0), shape, ink, filled) }
      } else if kind == "bar" {
        let (paint, edge) = payload
        rect((.04, -.065), (.58, .065), fill: paint, stroke: edge)
      } else if kind == "cross" {
        cross((.31, 0), payload)
      } else if kind == "bars" {
        // Two half-height bars side by side, one per paint (e.g. one per family).
        for (k, paint) in payload.enumerate() {
          rect((.04 + k * .28, -.065), (.30 + k * .28, .065), fill: paint, stroke: none)
        }
      } else if kind == "rule" {
        let (ink, dash) = payload
        line((0, 0), (.62, 0), stroke: (paint: ink, thickness: .5pt, dash: dash))
      }
    })
    box(baseline: 30%, glyph) + h(3pt) + text(size: fs, label)
  }
  entries.map(item).join(h(gap * 1cm))
}
