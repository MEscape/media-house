/* sc_fx_coin_burst: gold coins burst from a point and fall away.  Spec: {x?, y?, amount?, currency?}
   Coins leave the anchor (default lower middle) in two fans that keep the middle clear, spin (the disc narrows to its edge and
   widens again), fall under gravity with a little drag; a glint runs over each face; a soft
   warm flash marks the burst.  For a bargain, a jackpot, a sum that adds up.  Deterministic. */
SKINS.sc_fx_coin_burst = (P, K, tl) => {
  const S = UI.spec, rnd = K.rng((P.seed || 7) + 433);
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.04, inAt: Math.max(0, UI.time().imp - 0.1) });
  const am = FX.amount(0.55), c = FX.point(0.82, 0.92), cur = String(S.currency || "€");
  const t0 = t.imp, n = Math.round(16 + am * 40), coins = [];
  for (let i = 0; i < n; i++) {
    // two fans to the upper left and right: the speaker above the anchor stays clear
    const side = i % 2 ? 1 : -1, a = -Math.PI / 2 + side * (0.35 + rnd() * 0.75), v = 900 + rnd() * 900, z = 0.6 + rnd() * 0.7;
    coins.push({ p: { x0: c.x, y0: c.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, k: 0.9, g: 2300 }, r: 26 * z + 10,
      spin: 5 + rnd() * 9, ph: rnd() * 6.28, d: rnd() * 0.12, tilt: (rnd() - 0.5) * 0.8 });
  }
  function coin(r, sx, face) {
    ctx.save(); ctx.scale(Math.max(0.08, sx), 1);
    const g = ctx.createRadialGradient(-r * 0.35, -r * 0.4, r * 0.1, 0, 0, r);
    g.addColorStop(0, "#FFF4B8"); g.addColorStop(0.45, "#F2C33A"); g.addColorStop(1, "#A8741A");
    ctx.beginPath(); ctx.arc(0, 0, r, 0, 6.283); ctx.fillStyle = g; ctx.fill();
    ctx.lineWidth = r * 0.12; ctx.strokeStyle = "#C38E22"; ctx.stroke();
    ctx.beginPath(); ctx.arc(0, 0, r * 0.72, 0, 6.283); ctx.lineWidth = r * 0.06; ctx.strokeStyle = "rgba(255,240,180,.7)"; ctx.stroke();
    if (face && sx > 0.35) { ctx.fillStyle = "rgba(140,90,10,.85)"; ctx.font = `800 ${Math.round(r * 1.05)}px ${UI.F.black}`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(cur, 0, r * 0.06); }
    ctx.restore();
  }
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    const u0 = s - t0;
    if (u0 >= 0 && u0 < 0.5) FX.glow(ctx, c.x, c.y, 420, "rgba(255,200,80,.9)", 0.55 * (1 - u0 / 0.5));
    for (const m of coins) {
      const u = u0 - m.d;
      if (u < 0) continue;
      const q = FX.fly(m.p, u);
      if (q.y > FX.H + 80) continue;
      const sp = Math.cos(u * m.spin + m.ph);
      ctx.save(); ctx.translate(q.x, q.y); ctx.rotate(m.tilt);
      coin(m.r, Math.abs(sp), sp >= 0);
      const gl = Math.max(0, Math.sin(u * m.spin * 0.5 + m.ph));        // glint
      if (gl > 0.9) FX.glow(ctx, -m.r * 0.3, -m.r * 0.3, m.r * 1.4, "rgba(255,255,255,.95)", (gl - 0.9) * 8);
      ctx.restore();
    }
  });
};
