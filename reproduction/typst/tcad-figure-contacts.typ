// TCAD copy of mis-figure-11.typ: one-column layout, Times text.
#import "mis-draw.typ": *
#import "@preview/cetz:0.4.2"
#set page(width:auto,height:auto,margin:4pt)
#set text(font:"Times New Roman",size:8pt)
#show math.equation: set text(font:"STIX Two Math")

// Direct contacts. The logical pattern (left) is one edge between a copy of u
// and a copy of w where a line ends; nothing crosses. The atoms (right) keep
// each line an induced path and join the two lines by that single edge
// (orange). Dashed stubs show where the lines continue.
#let edge-ink = rgb("d55e00")
// A copy is a circle named by its owner; a middle vertex is a small dot.
#let copy-dot(p, owner) = {
  import cetz.draw: *
  circle(p, radius:.15, fill:white, stroke:.8pt)
  content(p, text(size:7pt, style:"italic", owner))
}
#let middle-dot(p) = {
  import cetz.draw: *
  circle(p, radius:.085, fill:black, stroke:none)
}
// Logical pattern, drawn in the same orientation as its atoms: line u
// (black copy), line w (open copy), and the edge between the two copies.
#let logical(kind) = cetz.canvas({
  import cetz.draw: *
  rect((-.1,-.8),(1.9,.8),stroke:none)
  if kind == "two" {
    // Both lines end: u arrives from the upper right, w from the lower left.
    line((1.7,.6),(1.2,0),stroke:.8pt)
    line((0,-.6),(.6,0),stroke:.8pt)
    line((.6,0),(1.2,0),stroke:(paint:edge-ink,thickness:1.4pt))
    copy-dot((1.2,0),"u"); copy-dot((.6,0),"w")
  } else {
    // u passes vertically; w arrives from the left and ends next to it.
    line((1.3,.75),(1.3,-.75),stroke:.8pt)
    line((0,0),(.7,0),stroke:.8pt)
    line((.7,0),(1.3,0),stroke:(paint:edge-ink,thickness:1.4pt))
    copy-dot((1.3,0),"u"); copy-dot((.7,0),"w")
  }
})
// Atoms: copies named by owner, middle vertices small; the edge between the
// two lines orange.
#let atoms(c, s: .62) = cetz.canvas({
  import cetz.draw: *
  let xy(p) = (s*(p.at(0) + p.at(1)/2), s*calc.sqrt(3)*p.at(1)/2)
  let site = (:)
  for n in c.kept.nodes { site.insert(n.id, xy(n.position)) }
  for e in c.kept.edges {
    let across = (e.source in c.first) != (e.target in c.first)
    line(site.at(e.source), site.at(e.target),
      stroke: if across {(paint:edge-ink,thickness:1.4pt)} else {.8pt})
  }
  for p in c.pins {
    let (x,y) = site.at(p)
    let (dx,dy) = xy(c.exits.at(p))
    let n = calc.sqrt(dx*dx+dy*dy)
    line((x,y),(x+.55*dx/n,y+.55*dy/n),stroke:(thickness:.8pt,dash:"dashed"))
  }
  // Along each line, atoms at an even distance from the contact are copies.
  for (path, owner) in ((c.first, "u"), (c.second, "w")) {
    let k = path.position(a => a in c.contact)
    for (i, a) in path.enumerate() {
      if calc.even(i - k) { copy-dot(site.at(a), owner) } else { middle-dot(site.at(a)) }
    }
  }
})
#let arrow = cetz.canvas({
  import cetz.draw: *
  line((0,0),(.7,0),stroke:.7pt,mark:(end:(symbol:">",fill:black)))
})
#let row(kind, c) = grid(columns:3,column-gutter:6pt,align:horizon,logical(kind),arrow,atoms(c))

// One column: the two contacts stacked, the key in two rows.
#grid(columns:1,row-gutter:8pt,align:center+bottom,
  panel(row("two",data.contacts.two),[(a) end to end],size:8pt),
  panel(row("three",data.contacts.three),[(b) end to side],size:8pt),
)
#v(5pt)
#align(center,grid(columns:(.5cm,auto,.5cm,auto,.5cm,auto),column-gutter:5pt,
  align:(center+horizon,left+horizon),
  cetz.canvas({copy-dot((0,0),"u")}),[copy ($u$ or $w$)],
  cetz.canvas({middle-dot((0,0))}),[middle vertex],
  cetz.canvas({import cetz.draw: *; line((0,0),(.45,0),stroke:(paint:edge-ink,thickness:1.4pt))}),[source edge],
))
