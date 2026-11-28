/* sc_trans_ink: transition (ink wash). Spec: {cut?}
   Dark ink blots with organic, fibrous edges (a fixed-seed turbulence displaces their outline)
   spread from a few seeded points until the frame is covered at `cut` (default: the middle); then
   the wash clears the same way, holes opening in the ink.  A thin, translucent bleed of the same ink
   runs just ahead of the edge.  Transparent at start and end. */
SKINS.sc_trans_ink = (P, K, tl) => {
  const S = UI.spec, T = UI.T, d = P.duration;
  const mid = Math.min(Math.max(Number(S.cut) || d / 2, 0.12), d - 0.12), end = d - 0.04;
  const root = UI.full().g, rnd = K.rng((P.seed || 7) + 53);
  const sv = K.svgBox(1920, 1080, root, { left: "0px", top: "0px" });
  const uid = "ink" + (P.seed || 7);
  const defs = K.svg("defs", {}, sv.svg);
  const filt = K.svg("filter", { id: uid + "f", x: "-10%", y: "-10%", width: "120%", height: "120%" }, defs);
  K.svg("feTurbulence", { type: "fractalNoise", baseFrequency: "0.011", numOctaves: 3, seed: (P.seed || 7) % 97, result: "n" }, filt);
  K.svg("feDisplacementMap", { in: "SourceGraphic", in2: "n", scale: 110, xChannelSelector: "R", yChannelSelector: "G" }, filt);
  const mask = K.svg("mask", { id: uid + "m", maskUnits: "userSpaceOnUse", x: 0, y: 0, width: 1920, height: 1080 }, defs);
  K.svg("rect", { x: 0, y: 0, width: 1920, height: 1080, fill: "#fff" }, mask);
  const holes = K.svg("g", { filter: `url(#${uid}f)` }, mask);
  const layer = K.svg("g", { mask: `url(#${uid}m)` }, sv.svg);
  const wash = K.svg("g", { filter: `url(#${uid}f)`, opacity: 0.38 }, layer);
  const ink = K.svg("g", { filter: `url(#${uid}f)` }, layer);
  /* seeded blot centres (5), each with a lag; radius that covers the frame from that centre */
  const pts = [[0.22, 0.3], [0.74, 0.24], [0.5, 0.62], [0.16, 0.8], [0.86, 0.78]].map(([x, y], i) => ({
    x: 1920 * (x + (rnd() - 0.5) * 0.08), y: 1080 * (y + (rnd() - 0.5) * 0.08), lag: i === 2 ? 0 : 0.08 + rnd() * 0.22 }));
  const R = 2300;
  const mk = (g, fill) => pts.map((p) => K.svg("circle", { cx: p.x.toFixed(1), cy: p.y.toFixed(1), r: 0, fill }, g));
  const cw = mk(wash, "#121317"), ci = mk(ink, "#121317"), ch = mk(holes, "#000");
  const grow = (els, t0, t1, ease, extra) => pts.forEach((p, i) => {
    const o = { r: 0 }, at = t0 + p.lag * (t1 - t0);
    tl.fromTo(o, { r: 0 }, { r: R + extra, duration: Math.max(0.05, t1 - at), ease, immediateRender: false,
      onUpdate: () => els[i].setAttribute("r", o.r.toFixed(1)) }, at);
  });
  grow(cw, 0, mid, "power2.in", 60);
  grow(ci, 0.03, mid, "power2.in", 0);
  grow(ch, mid + 0.01, end, "power2.out", 0);
  tl.set(sv.box, { opacity: 1 }, 0);
  tl.set(sv.box, { opacity: 0 }, end);
};
