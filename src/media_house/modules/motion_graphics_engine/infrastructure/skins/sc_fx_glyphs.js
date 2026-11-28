/* sc_fx_glyphs: reaction symbols float up around the speaker.  Spec: {glyph?: "?"|"!"|"€"|"%",
   amount?, x?, y?}
   A few large symbols in the accent / white pop in one after another around the anchor (default:
   the speaker's head), tilt, bob gently and float upwards while fading; a soft shadow keeps them
   readable on any footage.  "?" for doubt, "!" for surprise, "€" for money talk.
   Deterministic. */
SKINS.sc_fx_glyphs = (P, K, tl) => {
  const S = UI.spec, T = UI.T, rnd = K.rng((P.seed || 7) + 1201);
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.01 });
  const glyph = String(S.glyph || "?").slice(0, 2), am = FX.amount(0.5), c = FX.point(0.5, 0.32);
  const n = Math.round(3 + am * 4), items = [];
  for (let i = 0; i < n; i++) {
    const a = -Math.PI / 2 + (i - (n - 1) / 2) * 0.55 + (rnd() - 0.5) * 0.2, r = 230 + rnd() * 120;
    items.push({ x: c.x + Math.cos(a) * r * 1.3, y: c.y + Math.sin(a) * r * 0.55, d: t.inAt + i * 0.13, size: 90 + rnd() * 70,
      rot: (rnd() - 0.5) * 0.6, col: i % 3 === 1 ? "#FFFFFF" : T.accent, ph: rnd() * 6.28 });
  }
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    for (const g of items) {
      const u = s - g.d;
      if (u < 0) continue;
      const pop = u < 0.22 ? 1 - Math.pow(1 - u / 0.22, 3) * 1 : 1, over = u < 0.32 ? 1 + 0.08 * Math.sin((u / 0.32) * Math.PI) : 1;
      const a = Math.min(1, u / 0.12) * (s > t.exitAt ? 1 - (s - t.exitAt) / t.ex : 1);
      ctx.save(); ctx.translate(g.x, g.y - u * 40 + Math.sin(u * 3 + g.ph) * 6); ctx.rotate(g.rot + Math.sin(u * 2 + g.ph) * 0.06);
      ctx.scale(pop * over, pop * over); ctx.globalAlpha = Math.max(0, a);
      ctx.font = `800 ${Math.round(g.size)}px ${UI.F.black}`;
      ctx.shadowColor = "rgba(0,0,0,.55)"; ctx.shadowBlur = 18; ctx.shadowOffsetY = 6;
      ctx.fillStyle = g.col; ctx.fillText(glyph, 0, 0);
      ctx.restore();
    }
  });
};
