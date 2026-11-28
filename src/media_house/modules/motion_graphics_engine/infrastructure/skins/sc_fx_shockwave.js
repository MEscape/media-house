/* sc_fx_shockwave: an impact at a point.  Spec: {x?, y?, amount?, palette?}
   On each hit: a short hot flash, a bright ring that races out and thins (ease-out), a second
   fainter ring after it, a few dust puffs and debris specks thrown outwards.  For a bang, a heavy
   item landing, a "boom" in the speech.  No camera shake here (the edit's punch-in does that).
   Deterministic. */
SKINS.sc_fx_shockwave = (P, K, tl) => {
  const rnd = K.rng((P.seed || 7) + 823);
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.02, inAt: Math.max(0, UI.time().imp - 0.04) });
  const am = FX.amount(0.5), c = FX.point(0.5, 0.9), pal = FX.palette(["#FFF3D6", "#FFB347"]);
  const hits = FX.hits(t, 1), debris = [];
  hits.forEach((h) => {
    for (let i = 0; i < Math.round(20 + am * 40); i++) {
      const a = rnd() * 6.283, v = 500 + rnd() * 1100;
      debris.push({ h, p: { x0: c.x, y0: c.y, vx: Math.cos(a) * v, vy: -Math.abs(Math.sin(a)) * v * 0.6, k: 3, g: 1400 }, r: 2 + rnd() * 4, life: 0.5 + rnd() * 0.5 });
    }
  });
  const R = 380 + am * 520;
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    for (const h of hits) {
      const u = s - h;
      if (u < 0 || u > 1.2) continue;
      if (u < 0.12) FX.glow(ctx, c.x, c.y, 300 + 900 * u, "rgba(255,245,220,1)", 0.9 * (1 - u / 0.12));
      [[0, 1], [0.12, 0.5]].forEach(([d, k]) => {
        const v = (u - d) / 0.75;
        if (v < 0 || v > 1) return;
        const e = 1 - Math.pow(1 - v, 3), r = 30 + R * e;
        ctx.globalAlpha = 0.75 * k * (1 - v); ctx.lineWidth = 14 * (1 - v) + 2; ctx.strokeStyle = pal[0];
        ctx.beginPath(); ctx.ellipse(c.x, c.y, r * 1.4, r * 0.28, 0, 0, 6.283); ctx.stroke();
        ctx.globalAlpha = k * (1 - v) * 0.3; ctx.lineWidth = 34 * (1 - v); ctx.strokeStyle = pal[1 % pal.length];
        ctx.beginPath(); ctx.ellipse(c.x, c.y, r * 1.3, r * 0.25, 0, 0, 6.283); ctx.stroke();
      });
      for (let i = 0; i < 6; i++) {                                    // dust puffs
        const a = i * 1.047 + 0.4, v = Math.min(1, u / 1.1), r = R * 0.55 * Math.sqrt(v);
        FX.glow(ctx, c.x + Math.cos(a) * r * 1.4, c.y + Math.sin(a) * r * 0.25, 90 + 120 * v, "rgba(200,190,175,.8)", 0.35 * (1 - v));
      }
    }
    ctx.globalAlpha = 1;
    for (const d of debris) {
      const u = s - d.h;
      if (u < 0 || u > d.life) continue;
      const q = FX.fly(d.p, u);
      ctx.globalAlpha = 1 - u / d.life; ctx.fillStyle = "#3A332C";
      ctx.beginPath(); ctx.arc(q.x, q.y, d.r, 0, 6.283); ctx.fill();
    }
    ctx.globalAlpha = 1;
  });
};
