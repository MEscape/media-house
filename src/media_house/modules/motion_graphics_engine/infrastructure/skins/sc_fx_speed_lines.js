/* sc_fx_speed_lines: radial speed lines rush toward the centre.  Spec: {x?, y?, amount?}
   Thin white wedges stream in from the frame edge toward the anchor and leave a clear centre (the
   speaker stays visible); they flicker in length frame to frame (seeded per frame index, so a
   frame is still reproducible).  A short comic emphasis for a surprise or a punch-in.
   Deterministic. */
SKINS.sc_fx_speed_lines = (P, K, tl) => {
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.05 });
  const am = FX.amount(0.5), c = FX.point(0.5, 0.45), n = Math.round(50 + am * 70), R = Math.hypot(FX.W, FX.H);
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    const rnd = K.rng((P.seed || 7) * 31 + Math.floor(s * 15)), clear = 330;
    ctx.fillStyle = "rgba(255,255,255,.75)";
    for (let i = 0; i < n; i++) {
      const a = (i / n) * 6.283 + rnd() * 0.05, w = 0.004 + rnd() * 0.01, inner = clear + rnd() * 240;
      ctx.beginPath(); ctx.moveTo(c.x + Math.cos(a) * inner, c.y + Math.sin(a) * inner);
      ctx.lineTo(c.x + Math.cos(a - w) * R, c.y + Math.sin(a - w) * R); ctx.lineTo(c.x + Math.cos(a + w) * R, c.y + Math.sin(a + w) * R);
      ctx.closePath(); ctx.fill();
    }
  });
};
