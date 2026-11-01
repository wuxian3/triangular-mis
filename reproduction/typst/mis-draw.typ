#import "@preview/cetz:0.4.2"
#let data = json("../data/mis-figures.json")

#let graph(g, width: 7, height: 4.8, atoms: true, numbered: false,
           pins: false, spacing: none, selected: none, routes: (), bounds: none,
           vertical-scale: 1, lattice: false, highlight: ()) = cetz.canvas({
  import cetz.draw: *
  let xy(p) = if g.coordinate_system == "triangular-axial" {
    (p.at(0) + p.at(1)/2, calc.sqrt(3)*p.at(1)/2)
  } else { (p.at(0), p.at(1)*vertical-scale) }
  let points = g.nodes.map(n => xy(n.position))
  for e in g.edges { for p in e.at("route", default: ()) { points.push(xy(p)) } }
  if bounds != none { points = bounds.map(xy) }
  let xs = points.map(p=>p.at(0))
  let ys = points.map(p=>p.at(1))
  let xmin = calc.min(..xs); let xmax = calc.max(..xs)
  let ymin = calc.min(..ys); let ymax = calc.max(..ys)
  let s = if spacing == none { calc.min((width - .7)/calc.max(xmax - xmin,1), (height - .7)/calc.max(ymax - ymin,1)) } else { spacing }
  // Atoms and edges shrink with the lattice spacing so that large maps stay legible.
  let dot = calc.min(.045, .2*s)
  let thick = calc.max(.35, calc.min(.65, 3.2*s))*1pt
  let pos(p) = { let p=xy(p); (width/2+s*(p.at(0)-(xmin+xmax)/2),height/2+s*(p.at(1)-(ymin+ymax)/2)) }
  let nodes = (:)
  for n in g.nodes { nodes.insert(n.id, n) }
  rect((0,0),(width,height),stroke:none)
  if lattice {
    assert(g.coordinate_system=="triangular-axial")
    let qs=g.nodes.map(n=>n.position.at(0))
    let rs=g.nodes.map(n=>n.position.at(1))
    let inside(p)={let p=xy(p);xmin<=p.at(0) and p.at(0)<=xmax and ymin<=p.at(1) and p.at(1)<=ymax}
    for q in range(calc.min(..qs),calc.max(..qs)+1) {
      for r in range(calc.min(..rs),calc.max(..rs)+1) {
        if inside((q,r)) {
          for (dq,dr) in ((1,0),(0,1),(1,-1)) {
            if inside((q+dq,r+dr)) {line(pos((q,r)),pos((q+dq,r+dr)),stroke:(paint:luma(90%),thickness:.2pt))}
          }
        }
      }
    }
  }
  for e in g.edges {
    let pts = if "route" in e {e.route} else {(nodes.at(e.source).position,nodes.at(e.target).position)}
    line(..pts.map(pos), stroke: (thickness:thick, dash:if e.at("kind",default:"")=="copy" {"dashed"} else {"solid"}))
  }
  for e in routes { line(..e.route.map(pos),stroke:(paint:rgb("9b2635"),thickness:1pt,dash:"dash-dotted")) }
  if atoms {
    for n in g.nodes {
      if n.at("kind",default:"")=="bend" {continue}
      let p = pos(n.position)
      if n.at("kind",default:"") in ("X25","CE9") {
        rect((p.at(0)-.12,p.at(1)-.12),(p.at(0)+.12,p.at(1)+.12),fill:white,stroke:.85pt)
      } else if numbered {
        circle(p,radius:.14,fill:white,stroke:.4pt)
        content(p,text(size:6.5pt,n.owner))
      } else {
        let pin = pins and n.id in ("p1","p2","p3","p4")
        let marked = n.id in highlight
        circle(p,radius:if pin {.075} else if selected!=none {.07} else if marked {dot*1.5} else {dot},
          fill:if pin or (selected!=none and not n.id.starts-with(selected)) {white} else if marked {rgb("d55e00")} else {black},
          stroke:if marked {none} else {.55pt})
        if pin {
          let dx=p.at(0)-width/2; let dy=p.at(1)-height/2
          let norm=calc.sqrt(dx*dx+dy*dy)
          content((p.at(0)+.28*dx/norm,p.at(1)+.28*dy/norm), $p_#n.id.slice(1)$)
        }
        if pins and n.id in ("a","b") {
          content((p.at(0)+if n.id=="b" {.2} else {0},p.at(1)-if n.id=="a" {.25} else {0}), if n.id=="a" {$a$} else {$b$})
        }
      }
    }
  }
})

#let panel(body, title, size: 9pt) = stack(dir:ttb,spacing:5pt,body,align(center,text(size:size,title)))
#let legend = grid(columns:(.5cm,auto,.5cm,auto),column-gutter:5pt,align:horizon,
  cetz.canvas({import cetz.draw: *;line((0,0),(.5,0),stroke:(thickness:.65pt,dash:"dashed"))}),
  [COPY (even)],
  cetz.canvas({import cetz.draw: *;line((0,0),(.5,0),stroke:.65pt)}),
  [Conflict (odd)],
)
