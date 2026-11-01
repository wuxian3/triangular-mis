// Annealing schedule of Sec. Quantum Annealing on Shared Hardware (simulation/e2_dynamics.py:schedule).
// Printed at its natural width (4.6 cm) as panel (a) beside tcad-figure-large-dyn (panels (b)-(e)), vertically centered. Omega(t) rises to Omega_max over the first 10% of T and falls to zero over
// the last 10%; Delta(t) rises linearly from -5 Omega_max to Delta_f in {1, 2} Omega_max,
// the two values of panels (b)-(e).
#import "plot-style.typ": *
#show: setup

#let omega-ink = rgb("cc3311")
#let delta-ink = rgb("117733")
#let finals = ((1.0, "dashed"), (2.0, none))
#let frame = (.85, 4.45, .75, 4.0)
#let x = (0, 1, false)
#let y = (-5.4, 2.4, false)
#let pos = axis-map(frame, x, y)

#let omega(s) = calc.max(0, calc.min(s / .1, 1, (1 - s) / .1))
#let delta(s, df) = -5 * (1 - s) + df * s

#block(width: 4.6cm, {
  set align(center)
  legend-row(gap: .3, (("line", (omega-ink, none, none, false), $Omega(t)$),))
  v(1pt)
  legend-row(gap: .3, (
    ..finals.map(((df, dash)) => ("line", (delta-ink, dash, none, false),
      if df == 1 { $Delta(t), Delta_f = Omega_max$ } else { $2 Omega_max$ })),
  ))
  v(2pt)
  cetz.canvas({
    import cetz.draw: *
    axes(frame, x, y,
      ((0, $0$), (.1, []), (.5, $T slash 2$), (.9, []), (1, $T$)),
      (-4, -2, 0, 2).map(v => (v, $#v$)),
      xlabel: [Time $t$], ylabel: [Strength ($Omega_max$)], ylabel-dx: .45,
      title: [(a) Schedule])
    let ss = range(101).map(k => k / 100)
    for (df, dash) in finals {
      line(..ss.map(s => pos(s, delta(s, df))), stroke: stroke-of(delta-ink, dash))
    }
    line(..(0, .1, .9, 1).map(s => pos(s, omega(s))), stroke: stroke-of(omega-ink, none))
  })
})
