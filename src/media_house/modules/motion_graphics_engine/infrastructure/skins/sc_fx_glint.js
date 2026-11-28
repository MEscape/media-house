/* sc_fx_glint: star glints twinkle on a target.  Spec: {x?, y?, w?, h?, amount?}
   A few four-point stars (thin cross of light with a soft core) appear one after another inside
   the target box (x, y centre; w, h size, 0..1 of the frame), grow, rotate a little and vanish;
   one larger glint lands on the impact.  For "neu", a shiny product, a clean result.
   Deterministic. */
SKINS.sc_fx_glint = (P, K, tl) => {
  const S = UI.spec, rnd = K.rng((P.seed || 7) + 1409);
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.01 });
  const c = FX.point(0.5, 0.5), bw = FX.clamp(FX.num(S.w, 0.3), 0.02, 1) * FX.W, bh = FX.clamp(FX.num(S.h, 0.3), 0.02, 1) * FX.H;
  const n = Math.round(4 + FX.amount(0.5) * 8), stars = [{ x: c.x + bw * 0.18, y: c.y - bh * 0.22, d: t.imp, r: 120 }];
  for (let i = 0; i < n; i++) stars.push({ x: c.x + (rnd() - 0.5) * bw, y: c.y + (rnd() - 0.5) * bh, d: t.inAt + rnd() * Math.max(0.3, t.exitAt - t.inAt - 0.6), r: 40 + rnd() * 50 });
  function star(x, y, r, a, rot) {
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.globalAlpha = a; ctx.fillStyle = "#FFFFFF";
    [[r, r * 0.06], [r * 0.55, r * 0.04]].forEach(([L, w], j) => {
      ctx.save(); ctx.rotate(j * Math.PI / 4);
      for (let k = 0; k < 2; k++) { ctx.rotate(Math.PI / 2 * k); ctx.beginPath(); ctx.moveTo(-L, 0); ctx.quadraticCurveTo(0, -w, L, 0); ctx.quadraticCurveTo(0, w, -L, 0); ctx.fill(); }
      ctx.restore();
    });
    ctx.restore();
    FX.glow(ctx, x, y, r * 0.45, "rgba(255,250,230,1)", a);
  }
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    ctx.globalCompositeOperation = "lighter";
    for (const st of stars) {
      const u = (s - st.d) / 0.55;
      if (u < 0 || u > 1) continue;
      const a = Math.sin(u * Math.PI);
      star(st.x, st.y, st.r * (0.4 + 0.6 * a), a, u * 0.5);
    }
    ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1;
  });
};
