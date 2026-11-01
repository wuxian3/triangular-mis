// Search region of the SAT encoding for fixed pins (Supplementary Sec. encoding).
// A hexagonal region W of radius 5 in axial coordinates, four pins with exit
// directions, their free lines p + t d(p) (t >= 1), and the sites excluded
// because they lie on a line or next to one. The remaining sites form W_P.
#import "@preview/cetz:0.4.2"
#set page(width:auto,height:auto,margin:4pt)
#set text(font:"Times New Roman",size:8pt)
#show math.equation: set text(font:"STIX Two Math")

#let ring = ((1,0),(0,1),(-1,1),(-1,0),(0,-1),(1,-1))
#let ink = rgb("0072b2")
#let warm = rgb("d55e00")
#let radius = 5
#let add(a, b) = (a.at(0)+b.at(0), a.at(1)+b.at(1))
#let times(d, t) = (t*d.at(0), t*d.at(1))
#let inside(p, r) = calc.max(calc.abs(p.at(0)), calc.abs(p.at(1)), calc.abs(p.at(0)+p.at(1))) <= r

// Pins p1..p4 with exit directions; p1, p3 form one channel and p2, p4 the other.
#let pins = (
  ((-3,0), (-1,0), ink, $p_1$),
  ((0,3), (0,1), warm, $p_2$),
  ((3,0), (1,0), ink, $p_3$),
  ((0,-3), (0,-1), warm, $p_4$),
)
#let sites = range(-radius, radius+1).map(q => range(-radius, radius+1).map(r => (q,r))).flatten().chunks(2).filter(p => inside(p, radius))
#let lines = pins.map(((p, d, ..rest)) => range(1, 2*radius).map(t => add(p, times(d, t))))
#let on-line = lines.flatten().chunks(2)
#let pin-sites = pins.map(x => x.at(0))
// Excluded: on a line, or next to one, except a pin next to its own first site.
#let excluded(p) = {
  if p in on-line { return true }
  if p in pin-sites { return false }
  ring.any(d => add(p, d) in on-line)
}

#cetz.canvas({
  import cetz.draw: *
  let s = .36
  let xy(p) = (s*(p.at(0)+p.at(1)/2), s*calc.sqrt(3)*p.at(1)/2)
  for (p, d, paint, _) in pins {
    let far = add(p, times(d, radius - 1))
    line(xy(p), xy(far), stroke:(paint:paint, thickness:.7pt, dash:"dashed"),
      mark:(end:(symbol:">", fill:paint, scale:.5)))
  }
  for p in sites {
    if p in pin-sites { continue }
    if excluded(p) {
      let (x, y) = xy(p)
      let r = .045
      line((x - r, y - r), (x + r, y + r), stroke:.45pt + luma(65%))
      line((x - r, y + r), (x + r, y - r), stroke:.45pt + luma(65%))
    } else {
      circle(xy(p), radius:.045, fill:black, stroke:none)
    }
  }
  for (p, d, paint, label) in pins {
    circle(xy(p), radius:.085, fill:white, stroke:.8pt + paint)
    // Label beside the pin, perpendicular to its line.
    let (dx, dy) = xy(d)
    let n = calc.sqrt(dx*dx + dy*dy)
    let (x, y) = xy(p)
    content((x - .24*dy/n, y + .24*dx/n), text(size:7.5pt, fill:paint, label))
  }
})
