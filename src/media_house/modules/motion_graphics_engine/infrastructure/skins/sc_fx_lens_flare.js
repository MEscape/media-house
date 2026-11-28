/* sc_fx_lens_flare: a light source sweeps across with an anamorphic flare.  Spec: {x?, y?,
   palette?, from?: "left"|"right"}
   A bright core with a long horizontal streak and a row of soft ghost discs on the line through
   the frame centre (as real lens ghosts move opposite to the source) travels across the upper
   frame; it peaks on the impact.  For a shine, a premium product, "new".  Deterministic. */
SKINS.sc_fx_lens_flare = (P, K, tl) => {
  const S = UI.spec;
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.25 });
  const pal = FX.palette(["#FFE6B0", "#8FD3FF", "#FF9F6E"]), right = S.from === "right";
  const y = FX.point(0.5, 0.12).y, cx = FX.W / 2, cy = FX.H / 2;
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    const k = FX.clamp((s - t.inAt) / Math.max(0.5, t.exitAt - t.inAt), 0, 1), e = FX.smooth(k);
    const x = right ? FX.W * (1.05 - 1.1 * e) : FX.W * (-0.05 + 1.1 * e);
    const peak = 1 - Math.min(1, Math.abs(s - t.imp) / 0.9) * 0.55;
    ctx.globalCompositeOperation = "lighter";
    FX.glow(ctx, x, y, 260, pal[0], 0.85 * peak);
    FX.glow(ctx, x, y, 70, "#FFFFFF", peak);
    const g = ctx.createLinearGradient(x - 900, 0, x + 900, 0);
    g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(0.5, pal[1 % pal.length]); g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.globalAlpha = 0.65 * peak; ctx.fillStyle = g; ctx.fillRect(x - 900, y - 3, 1800, 6);
    ctx.globalAlpha = 0.25 * peak; ctx.fillRect(x - 700, y - 14, 1400, 28);
    [[0.6, 40, 0], [1.2, 70, 1], [1.6, 26, 2], [2.1, 110, 1]].forEach(([f, r, ci]) => {
      const gx = x + (cx - x) * f, gy = y + (cy - y) * f;
      FX.glow(ctx, gx, gy, r, pal[ci % pal.length], 0.28 * peak);
    });
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
  });
};
