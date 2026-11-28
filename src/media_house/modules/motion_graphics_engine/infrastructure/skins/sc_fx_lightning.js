/* sc_fx_lightning: electric bolts strike on the beats.  Spec: {x?, y?, amount?, palette?}
   Each strike: a jagged bolt (seeded midpoint displacement) with side branches from the top of
   the frame down to the anchor, drawn as a white core inside a coloured glow, flickers 2-3 times
   in 0.25 s and decays; the sky glows with it.  For "Blitz", energy, a shock.  Deterministic. */
SKINS.sc_fx_lightning = (P, K, tl) => {
  const rnd = K.rng((P.seed || 7) + 911);
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.02, inAt: Math.max(0, UI.time().imp - 0.04) });
  const am = FX.amount(0.5), c = FX.point(0.8, 0.62), pal = FX.palette(["#9FD8FF"]);
  function bolt(x0, y0, x1, y1, rough, depth, out) {
    let pts = [[x0, y0], [x1, y1]];
    for (let d = 0; d < 7; d++) {
      const nx = [];
      for (let i = 0; i < pts.length - 1; i++) {
        const [ax, ay] = pts[i], [bx, by] = pts[i + 1], len = Math.hypot(bx - ax, by - ay);
        nx.push(pts[i], [(ax + bx) / 2 + (rnd() - 0.5) * len * rough, (ay + by) / 2 + (rnd() - 0.5) * len * rough * 0.3]);
      }
      nx.push(pts[pts.length - 1]); pts = nx;
    }
    out.push({ pts, w: depth === 0 ? 1 : 0.45 });
    if (depth < 2) for (let i = 0; i < 2 + Math.round(am * 2); i++) {
      const j = Math.floor(pts.length * (0.2 + rnd() * 0.5)), [bx, by] = pts[j];
      bolt(bx, by, bx + (rnd() - 0.5) * 500, by + 150 + rnd() * 250, rough * 1.1, depth + 1, out);
    }
    return out;
  }
  const strikes = FX.hits(t, 1 + Math.round(am)).map((h) => ({ h, segs: bolt(c.x + (rnd() - 0.5) * 300, -20, c.x, c.y, 0.5, 0, []) }));
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    ctx.globalCompositeOperation = "lighter"; ctx.lineJoin = "round"; ctx.lineCap = "round";
    for (const st of strikes) {
      const u = s - st.h;
      if (u < 0 || u > 0.55) continue;
      const fl = (u < 0.06 ? 1 : u < 0.1 ? 0.25 : u < 0.16 ? 0.9 : u < 0.2 ? 0.3 : 0.75) * Math.pow(1 - u / 0.55, 1.5);
      FX.glow(ctx, c.x, c.y * 0.6, 900, pal[0], 0.22 * fl);
      for (const sg of st.segs) {
        [[24, 0.22, pal[0]], [9, 0.6, pal[0]], [3.2, 1, "#FFFFFF"]].forEach(([w, a, col]) => {
          ctx.globalAlpha = a * fl * sg.w; ctx.strokeStyle = col; ctx.lineWidth = w * sg.w;
          ctx.beginPath(); sg.pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.stroke();
        });
      }
      FX.glow(ctx, c.x, c.y, 140, "#FFFFFF", fl);
    }
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
  });
};
