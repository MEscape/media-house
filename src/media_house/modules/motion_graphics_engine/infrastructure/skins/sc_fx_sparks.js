/* sc_fx_sparks: a burst of hot sparks from a point.  Spec: {x?, y?, amount?, palette?,
   mode?: "burst"|"fountain"}
   burst: sparks fly out in all directions on each hit, leave short light trails (additive), cool
   from white to gold to orange and fade; fountain: a steady spray upwards from the point for the
   hold (a gerb).  For a bang, a hot product, an energetic line.  Deterministic. */
SKINS.sc_fx_sparks = (P, K, tl) => {
  const S = UI.spec, rnd = K.rng((P.seed || 7) + 619);
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.03, inAt: Math.max(0, UI.time().imp - 0.08) });
  const am = FX.amount(0.55), c = FX.point(0.2, 0.55), fountain = S.mode === "fountain";
  const pal = FX.palette(["#FFFFFF", "#FFE7A3", "#FFC145", "#FF8A1F"]);
  const sp = [];
  const emit = (t0, n, spread, base, vmin, vmax, g) => {
    for (let i = 0; i < n; i++) {
      const a = base + (rnd() - 0.5) * spread, v = vmin + rnd() * (vmax - vmin);
      sp.push({ p: { x0: c.x, y0: c.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, k: 1.6 + rnd(), g }, t0: t0 + rnd() * 0.05,
        life: 0.55 + rnd() * 0.75, w: 1.6 + rnd() * 2.4 });
    }
  };
  if (fountain) {
    const n = Math.round(240 + am * 360);
    for (let i = 0; i < n; i++) emit(t.imp + (i / n) * (t.exitAt - t.imp - 0.3), 1, 0.5, -Math.PI / 2, 700, 1300, 1600);
  } else FX.hits(t, 1).forEach((h) => emit(h, Math.round(90 + am * 160), Math.PI * 2, 0, 300, 1500, 700));
  const col = (k) => pal[Math.min(pal.length - 1, Math.floor(k * pal.length))];
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    ctx.globalCompositeOperation = "lighter"; ctx.lineCap = "round";
    for (const m of sp) {
      const u = s - m.t0;
      if (u < 0 || u > m.life) continue;
      const k = u / m.life, a = Math.pow(1 - k, 1.4);
      const q = FX.fly(m.p, u), q0 = FX.fly(m.p, Math.max(0, u - 0.045));
      ctx.globalAlpha = a; ctx.strokeStyle = col(k); ctx.lineWidth = m.w * (1 - 0.5 * k);
      ctx.beginPath(); ctx.moveTo(q0.x, q0.y); ctx.lineTo(q.x, q.y); ctx.stroke();
    }
    ctx.globalAlpha = 1;
    FX.hits(t, 1).forEach((h) => { const u = s - h; if (!fountain && u >= 0 && u < 0.35) FX.glow(ctx, c.x, c.y, 260, "rgba(255,220,150,.9)", 0.7 * (1 - u / 0.35)); });
    if (fountain && s > t.imp && s < t.exitAt) FX.glow(ctx, c.x, c.y, 120, "rgba(255,230,170,.9)", 0.6);
    ctx.globalCompositeOperation = "source-over";
  });
};
