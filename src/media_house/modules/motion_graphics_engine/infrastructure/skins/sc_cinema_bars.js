/* sc_cinema_bars: cinematic letterbox over the footage. Spec: {ratio?: 1.78..3, label?}
   Two pure-black bars close in from the top and bottom edge to the chosen picture ratio (default
   2.39:1 = 138 px each on a 1080 p frame), hold for the whole part and open again at the exit.  An
   optional small label (e.g. "Das komplette Sortiment") fades in on the lower bar.  Transparent
   everywhere else: the footage is untouched, only covered by the bars.  Reusable for any
   "this is the showpiece" stretch: assortment overview, hero shot, flashback. */
SKINS.sc_cinema_bars = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.4);
  const ratio = Math.min(Math.max(Number(S.ratio) || 2.39, 1.78), 3);
  const bar = Math.round((1080 - 1920 / ratio) / 2);
  const root = UI.full().g;
  const mk = (top) => UI.el({ left: "0px", top: top + "px", width: "1920px", height: bar + "px", background: "#000" }, root);
  const up = mk(0), down = mk(1080 - bar);
  tl.set([up, down], { opacity: 0 }, 0);
  tl.set([up, down], { opacity: 1 }, t.inAt);
  tl.fromTo(up, { y: -bar }, { y: 0, duration: 0.8, ease: "expo.out", immediateRender: false }, t.inAt);
  tl.fromTo(down, { y: bar }, { y: 0, duration: 0.8, ease: "expo.out", immediateRender: false }, t.inAt);
  const text = S.label == null ? "" : String(S.label).trim();
  if (text && bar >= 60) {
    const size = UI.fitSize(text.toUpperCase(), 900, 30, 20, UI.F.bold);
    const lab = UI.text(down, text.toUpperCase(), { left: "96px", top: Math.round((bar - size * 1.15) / 2) + "px", fontSize: size + "px",
      color: T.ink, letterSpacing: "0.22em", opacity: 0 });
    UI.enter(tl, lab, t.inAt + 0.7, "rise", { d: 0.6, dy: 8 });
    tl.to(lab, { opacity: 0, duration: 0.3, ease: "power2.in" }, Math.max(t.inAt + 1.4, t.exitAt - 0.3));
  }
  tl.to(up, { y: -bar, duration: Math.min(t.ex, 0.7) + 0.1, ease: "power3.inOut" }, t.exitAt);
  tl.to(down, { y: bar, duration: Math.min(t.ex, 0.7) + 0.1, ease: "power3.inOut" }, t.exitAt);
};
