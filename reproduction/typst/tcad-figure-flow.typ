// TCAD Fig. 1: the compilation flow on the running example. Offline, gadget
// search builds the library. Online, the source graph is placed by both
// algorithms; each row shows the algorithm's intermediate result and its
// atom layout. The smaller layout is the output H.
#import "mis-draw.typ": *
#import "tcad-figure-grid.typ": scheme
#import "@preview/cetz:0.4.2"
#set page(width:auto,height:auto,margin:4pt)
#set text(font:"Times New Roman",size:8pt)
#show math.equation: set text(font:"STIX Two Math")

#let ink = rgb("0072b2")
#let gadget-thumb(kind, w, h) = graph(data.gadgets.at(kind).core,width:w,height:h,spacing:.2)
#let pattern-thumb(kind) = graph(data.gadgets.at(kind).pattern,width:1.1,height:1.0,spacing:.24)

// The plane graph of Stage 1 (as in tcad-figure-planar.typ, panel b),
// without copy labels: copies are small open circles.
#let network-thumb(width, height) = cetz.canvas({
  import cetz.draw: *
  let g = data.topology
  let pts = g.nodes.map(n => n.position)
  for e in g.edges { for p in e.route { pts.push(p) } }
  let xs = pts.map(p => p.at(0)); let ys = pts.map(p => p.at(1))
  let (x0, x1, y0, y1) = (calc.min(..xs), calc.max(..xs), calc.min(..ys), calc.max(..ys))
  let f(p) = (width*(p.at(0) - x0)/(x1 - x0), -height*(p.at(1) - y0)/(y1 - y0))
  for e in g.edges {
    let ps = e.route.map(f)
    if e.kind == "copy" { line(..ps, stroke:.6pt) }
    else { line(..ps, stroke:(thickness:.5pt, dash:"densely-dotted")) }
  }
  for n in g.nodes {
    let p = f(n.position)
    if n.kind == "X25" { rect((p.at(0)-.08,p.at(1)-.08),(p.at(0)+.08,p.at(1)+.08),fill:white,stroke:.7pt) }
    else if n.kind == "CE9" { rect((p.at(0)-.08,p.at(1)-.08),(p.at(0)+.08,p.at(1)+.08),fill:black,stroke:none) }
    else { circle(p, radius:.045, fill:white, stroke:.4pt) }
  }
})

#let gname(t) = text(font:"Helvetica",size:7pt,t)

#cetz.canvas({
  import cetz.draw: *
  let arr = (thickness:.8pt)
  let head = (end:(symbol:">",fill:black,scale:.7))
  let feed = (paint:ink,thickness:.8pt)
  let tip = (end:(symbol:">",fill:ink,scale:.7))
  let frame(a, b) = rect(a, b, radius:.08, fill:white, stroke:.6pt)

  // Reading order: the source graph (top left) runs through both placements
  // to the two atom layouts (right). The offline library sits underneath.

  // ---- Online: source graph and the two placements. ----
  content((1.35,5.3),graph(data.maps.Example.source,width:2.6,height:2.6))
  content((1.35,3.75),[Source graph $G$])

  rect((3.2,2.75),(10.6,7.3),radius:.1,stroke:(paint:luma(60%),thickness:.5pt,dash:"dashed"))
  frame((3.45,5.1),(10.35,7.1))
  content((5.35,6.1),align(center)[*Crossing-lattice*\ *placement*\ (Sec. VI)])
  content((8.75,6.1),std.scale(78%,reflow:true,scheme(data.grid.optimized,u:.32,labels:false)))
  frame((3.45,2.95),(10.35,4.95))
  content((5.35,3.95),align(center)[*Planarization*\ *placement*\ (Sec. VII)])
  content((8.75,3.95),network-thumb(2.6,1.6))

  line((2.75,5.0),(3.0,5.0),stroke:arr)
  line((3.0,5.0),(3.0,6.1),(3.45,6.1),stroke:arr,mark:head)
  line((3.0,5.0),(3.0,3.95),(3.45,3.95),stroke:arr,mark:head)

  // ---- Outputs, drawn at one lattice spacing so that their sizes compare. ----
  let sp = .085
  line((10.35,6.1),(11.0,6.1),stroke:arr,mark:head)
  content((13.85,5.85),graph(data.maps.Example.grid,spacing:sp,width:5.4,height:2.9))
  content((16.6,4.8),anchor:"east",[#data.maps.Example.grid.nodes.len() atoms])
  line((10.35,3.95),(11.0,3.95),stroke:arr,mark:head)
  content((12.85,2.55),graph(data.maps.Example.mapped,spacing:sp,width:3.0,height:3.4))
  content((14.6,2.55),anchor:"west",[#data.maps.Example.mapped.nodes.len() atoms])

  // ---- Offline: gadget search, once per pattern; feeds both placements. ----
  rect((0,0),(10.6,2.15),radius:.1,stroke:none,fill:luma(95%))
  frame((.25,.2),(2.65,1.95))
  content((.85,1.2),pattern-thumb("X25")); content((2.05,1.2),pattern-thumb("CE9"))
  content((1.45,.42),[Patterns])
  frame((3.25,.2),(5.45,1.95))
  content((4.35,1.075),align(center)[*Gadget*\ *search*\ (Sec. V)])
  frame((6.05,.2),(10.35,1.95))
  content((7.2,1.22),gadget-thumb("X25",1.9,1.0))
  content((9.25,1.22),gadget-thumb("CE9",1.2,.7))
  content((7.2,.42),gname[CROSS])
  content((9.25,.42),gname[CROSS+EDGE])
  line((2.65,1.075),(3.25,1.075),stroke:arr,mark:head)
  line((5.45,1.075),(6.05,1.075),stroke:arr,mark:head)
  line((8.2,1.95),(8.2,2.75),stroke:feed,mark:tip)
})
