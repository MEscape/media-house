/* sc_fx_smoke: coloured smoke rolls in.  Spec: {x?, y?, amount?, palette?, from?: "bottom"|"point"}
   Soft puffs (layered radial gradients) bloom from the bottom edge (or the anchor), grow, rise,
   drift sideways and thin out; overlapping puffs build a cloud.  Colour from the palette (a smoke
   bomb in pink: palette ["#FF5FA2"]).  For smoke products, a mysterious line, a fade into a
   reveal.  Deterministic. */
SKINS.sc_fx_smoke = (P, K, tl) => {
  const S = UI.spec, rnd = K.rng((P.seed || 7) + 1031);
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.4 });
  const am = FX.amount(0.5), pal = FX.palette(["#D9D6D0"]), c = FX.point(0.5, 0.85), bottom = S.from !== "point";
  const n = Math.round(18 + am * 30), puffs = [];
  for (let i = 0; i < n; i++) {
    puffs.push({ x: bottom ? rnd() * FX.W : c.x + (rnd() - 0.5) * 160, y: bottom ? FX.H + 60 : c.y, d: (i / n) * Math.max(0.5, t.exitAt - t.inAt - 0.8) + t.inAt,
      vx: (rnd() - 0.5) * 120, vy: -(60 + rnd() * 140), r0: 80 + rnd() * 80, gr: 90 + rnd() * 120, c: pal[i % pal.length], ph: rnd() * 6.28 });
  }
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    for (const p of puffs) {
      const u = s - p.d;
      if (u < 0) continue;
      const r = p.r0 + p.gr * u, x = p.x + p.vx * u + Math.sin(u * 0.9 + p.ph) * 30, y = p.y + p.vy * u;
      const a = Math.min(1, u / 0.6) * Math.max(0, 1 - u / 4.5) * 0.8;
      FX.glow(ctx, x, y, r, p.c, a);
      FX.glow(ctx, x - r * 0.25, y - r * 0.2, r * 0.6, "rgba(255,255,255,.5)", a * 0.35);
    }
  });
};
