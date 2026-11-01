// TCAD gadget figure. (a) Why gadgets are needed: a direct crossing of two
// chains creates unwanted edges. (b, c) The two gadgets and their reduced tensors.
// (d) The pin conditions, shown on CROSS+EDGE.
#import "mis-draw.typ": *
#import "@preview/cetz:0.4.2"
#set page(width:auto,height:auto,margin:4pt)
#set text(font:"Times New Roman",size:8pt)
#show math.equation: set text(font:"STIX Two Math")

#let arrow(width, height, above: []) = cetz.canvas({
  import cetz.draw: *
  rect((0,0),(width,height),stroke:none)
  line((.08,height/2),(width - .08,height/2),stroke:.7pt,mark:(end:(symbol:">",fill:black)))
  content((width/2,height/2+.3),above)
})
#let gadget(kind, core-width, height) = grid(
  columns:(1.7cm,.7cm,core-width*1cm),column-gutter:3pt,align:center+horizon,
  graph(data.gadgets.at(kind).pattern,width:1.7,height:height,pins:true,spacing:.35),
  arrow(.7,height,above:[$+#data.gadgets.at(kind).offset$]),
  graph(data.gadgets.at(kind).core,width:core-width,height:height,pins:true,spacing:.36),
)

// (a) Chain w (black) passes chain u (blue) directly. Its atoms come within
// one lattice step of u and add the unwanted edges (vermilion).
#let direct-panel = cetz.canvas({
  import cetz.draw: *
  let s = .46
  let xy(p) = (s*(p.at(0)+p.at(1)/2), s*calc.sqrt(3)*p.at(1)/2)
  let (x0,x1,y0,y1) = (-1.25,1.25,-1.35,1.35)
  rect((x0,y0),(x1,y1),stroke:none)
  for q in range(-6,7) { for r in range(-4,5) {
    let p = xy((q,r))
    if p.at(0) > x0 and p.at(0) < x1 and p.at(1) > y0 and p.at(1) < y1 {
      circle(p,radius:.025,fill:luma(75%),stroke:none)
    }
  } }
  let ink = rgb("0072b2")
  let bad = rgb("d55e00")
  let u = range(-2,3).map(q=>(q,0))
  let w = ((1,-2),(0,-1),(0,1),(-1,2))
  for (a,b) in (((-1,0),(0,-1)),((0,0),(0,-1)),((0,0),(0,1)),((1,0),(0,1))) {
    line(xy(a),xy(b),stroke:(paint:bad,thickness:.9pt))
  }
  for i in range(u.len() - 1) { line(xy(u.at(i)),xy(u.at(i+1)),stroke:(paint:ink,thickness:.7pt)) }
  for (i,j) in ((0,1),(2,3)) { line(xy(w.at(i)),xy(w.at(j)),stroke:.7pt) }
  for p in u { circle(xy(p),radius:.065,fill:ink,stroke:none) }
  for p in w { circle(xy(p),radius:.065,fill:black,stroke:none) }
  content(xy((-2.7,0)),text(fill:ink)[$u$])
  content(xy((-1.75,2.2)),$w$)
})

// Legend for (a), set in the slot that holds the tables in (b, c).
#let swatch(paint, dot) = cetz.canvas({
  import cetz.draw: *
  line((0,0),(.5,0),stroke:(paint:paint,thickness:if dot {.7pt} else {.9pt}))
  if dot { for x in (0,.5) { circle((x,0),radius:.065,fill:paint,stroke:none) } }
})
#let direct-legend = grid(columns:2,column-gutter:5pt,row-gutter:5pt,align:left+horizon,
  swatch(rgb("0072b2"),true), [Chain $u$],
  swatch(black,true), [Chain $w$],
  swatch(rgb("d55e00"),false), [Unwanted edge],
)
// (d) Pin conditions on CROSS+EDGE. Sites are axial, from the CE9 core in
// data/mis-figures.json; the exit directions pass (G1) and (G2). Each pin's first
// site (dot) and exit direction (dashed) sit on a highlighter band in the
// colour of its channel; the two bands run through the gadget and cross.
#let ce-sites = (
  p1:(-1,1), p2:(-3,0), p3:(0,-1), p4:(0,0),
  v01:(-2,-1), v02:(-1,-1), v03:(-3,1), v04:(-1,0), v05:(-2,1),
)
#let ce-rays = (p1:(0,1), p2:(-1,0), p3:(1,-1), p4:(1,0))
#let channel-ink = (p1:rgb("0072b2"), p3:rgb("0072b2"), p2:rgb("009e73"), p4:rgb("009e73"))
// Dashed arrow from a pin along its exit direction, and the highlighter band under it.
#let reserved(a, b) = {
  import cetz.draw: *
  line(a,b,stroke:(thickness:.5pt,dash:"dashed"),mark:(end:(symbol:">",fill:black,scale:.5)))
}
#let band(..pts, ink: black) = {
  import cetz.draw: *
  line(..pts,stroke:(paint:ink.transparentize(60%),thickness:3pt,cap:"round",join:"round"))
}
#let pins-panel = cetz.canvas({
  import cetz.draw: *
  let s = .44
  let xy(p) = (s*(p.at(0)+p.at(1)/2), s*calc.sqrt(3)*p.at(1)/2)
  let add(p, d, t) = (p.at(0)+t*d.at(0), p.at(1)+t*d.at(1))
  let ring = ((1,0),(0,1),(-1,1),(-1,0),(0,-1),(1,-1))
  let (x0,x1,y0,y1) = (-2.1,1.05,-1.35,1.35)
  rect((x0,y0),(x1,y1),stroke:none)
  for q in range(-8,6) { for r in range(-5,5) {
    let p = xy((q,r))
    if p.at(0) > x0 and p.at(0) < x1 and p.at(1) > y0 and p.at(1) < y1 {
      circle(p,radius:.022,fill:luma(75%),stroke:none)
    }
  } }
  // Each channel band runs from one pin's arrow tip through the gadget to the
  // other's. The p1p3 band follows the edges p1-v04-p3, so both bands cross at v04.
  for (u,v,via) in (("p1","p3",("v04",)),("p2","p4",())) {
    let (pu,pv) = (ce-sites.at(u),ce-sites.at(v))
    band(xy(add(pu,ce-rays.at(u),2.05)),xy(pu),..via.map(n=>xy(ce-sites.at(n))),xy(pv),
      xy(add(pv,ce-rays.at(v),2.05)),ink:channel-ink.at(u))
  }

  for (pin,d) in ce-rays {
    let p = ce-sites.at(pin)
    reserved(xy(p),xy(add(p,d,2.2)))
  }
  let names = ce-sites.keys()
  for (i,a) in names.enumerate() { for b in names.slice(i+1) {
    let (pa,pb) = (ce-sites.at(a),ce-sites.at(b))
    if (pb.at(0)-pa.at(0),pb.at(1)-pa.at(1)) in ring { line(xy(pa),xy(pb),stroke:.55pt) }
  } }
  for (pin,d) in ce-rays { circle(xy(add(ce-sites.at(pin),d,1)),radius:.065,fill:black,stroke:none) }
  for (name,p) in ce-sites {
    let pin = name.starts-with("p")
    circle(xy(p),radius:if pin {.12} else {.05},fill:if pin {white} else {black},stroke:.55pt)
    // Pin p_i carries its index i inside the circle.
    if pin { content(xy(p),text(size:6pt)[#name.slice(1)]) }
  }
})
#let channel-swatch(ink) = cetz.canvas({
  import cetz.draw: *
  band((0,0),(.55,0),ink:ink)
  circle((0,0),radius:.065,fill:black,stroke:none)
  reserved((.12,0),(.6,0))
})
#let pins-legend = grid(columns:2,column-gutter:5pt,row-gutter:5pt,align:left+horizon,
  cetz.canvas({import cetz.draw: *; circle((0,0),radius:.12,fill:white,stroke:.55pt); content((0,0),text(size:6pt)[$i$]); rect((-.12,-.12),(.6,.12),stroke:none)}), [Pin $p_i$],
  channel-swatch(rgb("0072b2")), [Channel $p_1 p_3$],
  channel-swatch(rgb("009e73")), [Channel $p_2 p_4$],
)
#let cap(body) = align(center,text(size:8pt,body))
#let name(body) = text(font:"Helvetica",size:7pt,body)
// Reduced MIS values as a booktabs table; s = p1 p2 p3 p4, unlisted states are irrelevant.
#let tensor-strip(kind, values) = {
  let offset = data.gadgets.at(kind).offset
  let value(v) = if v == none { $-infinity$ } else { $#v$ }
  table(columns:5,stroke:none,inset:(x:4pt,y:2pt),align:(left,)+(center,)*4,
    table.hline(stroke:.6pt),
    [$p_1 p_2 p_3 p_4$], [$0000$], [$1010$], [$0101$], [$1111$],
    table.hline(stroke:.4pt),
    [$tilde(bold(alpha))(R)$], ..values.map(value),
    [$tilde(bold(alpha))(H_S)$], ..values.map(v => value(if v == none { none } else { v + offset })),
    table.hline(stroke:.6pt),
  )
}
#grid(columns:4,column-gutter:12pt,row-gutter:(4pt,6pt),align:(center+horizon,center+top,center+top),
  direct-panel,
  gadget("X25",2.6,2.6),
  gadget("CE9",1.8,2.6),
  pins-panel,
  align(center+horizon,direct-legend),
  tensor-strip("X25", (2,3,3,4)),
  tensor-strip("CE9", (2,3,3,none)),
  align(center+horizon,pins-legend),
  cap[(a) Direct crossing],
  cap[(b) #name[CROSS] (#data.gadgets.X25.core.nodes.len() atoms)],
  cap[(c) #name[CROSS+EDGE] (#data.gadgets.CE9.core.nodes.len() atoms)],
  cap[(d) Pin conditions],
)
