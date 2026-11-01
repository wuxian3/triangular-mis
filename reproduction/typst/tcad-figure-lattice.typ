#import "@preview/cetz:0.4.2"
#set page(width: auto, height: auto, margin: 4pt)
#set text(font: "Times New Roman", size: 8pt)
#show math.equation: set text(font: "STIX Two Math")

#let atoms = ((0, 0), (1, 0), (0, 1), (2, 0), (2, 1), (1, 2), (2, 2), (0, 3))
#let adjacent(a, b) = {
  let dq = b.at(0) - a.at(0)
  let dr = b.at(1) - a.at(1)
  dq*dq + dq*dr + dr*dr == 1
}
#let edges = {
  let result = ()
  for (i, a) in atoms.enumerate() {
    for j in range(i + 1, atoms.len()) {
      if adjacent(a, atoms.at(j)) { result.push((i, j)) }
    }
  }
  result
}
// Hand-enumerated edges: two triangles joined by a path, with one pendant vertex.
#assert(edges == ((0, 1), (0, 2), (1, 2), (1, 3), (3, 4),
  (4, 5), (4, 6), (5, 6), (5, 7)))

#let sites = {
  let result = ()
  for q in range(3) { for r in range(4) { result.push((q, r)) } }
  result
}
#let pos(p) = (.12 + .78*(p.at(0) + p.at(1)/2), .1 + .78*calc.sqrt(3)*p.at(1)/2)
#let blockade-radius = 1.25*.78
#let blockade-center = pos(atoms.at(5))
#let blocked-sites = sites.filter(p => {
  let (x, y) = pos(p)
  p != atoms.at(5) and (calc.pow(x - blockade-center.at(0), 2) +
    calc.pow(y - blockade-center.at(1), 2)) < blockade-radius*blockade-radius
})
// The circle about atom 6 must contain exactly its six nearest lattice neighbors.
#assert(blocked-sites == ((0, 2), (0, 3), (1, 1), (1, 3), (2, 1), (2, 2)))
#let panel(lattice: false) = cetz.canvas({
  import cetz.draw: *
  rect((-.25, -.5), (3.05, 2.6), stroke: none)
  if lattice {
    for (i, a) in sites.enumerate() {
      for b in sites.slice(i + 1) {
        if adjacent(a, b) {
          line(pos(a), pos(b), stroke: (paint: luma(70%), thickness: .45pt))
        }
      }
    }
    for p in sites {
      if p not in atoms {
        circle(pos(p), radius: .055, fill: white, stroke: (paint: luma(55%), thickness: .5pt))
      }
    }
    circle(blockade-center, radius: blockade-radius, stroke: (paint: luma(40%), thickness: .8pt, dash: "dashed"))
    let tip = (blockade-center.at(0) + blockade-radius*calc.cos(30deg),
      blockade-center.at(1) + blockade-radius*calc.sin(30deg))
    line(blockade-center, tip, stroke: (paint: luma(40%), thickness: .6pt))
    content((blockade-center.at(0) + .32, blockade-center.at(1) + .42), $R_b$)
    line((.12, -.22), (.9, -.22), stroke: .5pt)
    for x in (.12, .9) { line((x, -.275), (x, -.165), stroke: .5pt) }
    content((.51, -.4), $a$)
  } else {
    for (i, j) in edges { line(pos(atoms.at(i)), pos(atoms.at(j)), stroke: .8pt) }
  }
  for (i, p) in atoms.enumerate() {
    circle(pos(p), radius: .11, fill: black, stroke: none)
    content(pos(p), text(size: 6.5pt, fill: white)[#(i + 1)])
  }
})

#let arrow = cetz.canvas({
  import cetz.draw: *
  line((0, 0), (.55, 0), stroke: .8pt, mark: (end: (symbol: ">", fill: black)))
})

#grid(columns: (auto, .65cm, auto), column-gutter: 4pt, row-gutter: 5pt, align: center + horizon,
  panel(lattice: true), arrow, panel(),
  [(a) Atom positions], [], [(b) Induced graph],
)
