/* sc_fx_spotlight: the frame dims except a soft ellipse on the target.  Spec: {x?, y?, w?, h?,
   dim?: 0..1, label?}
   The dim closes in from the edges onto the target (x, y centre; w, h size, all 0..1 of the
   frame), the target stays fully lit with a feathered edge and a thin accent ring; optional small
   label beside it.  For "look at this" on a screen recording or a product in the hand.
   Deterministic. */
SKINS.sc_fx_spotlight = (P, K, tl) => {
  const S = UI.spec, T = UI.T;
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.01 });
  const c = FX.point(0.5, 0.5), w = FX.clamp(FX.num(S.w, 0.3), 0.05, 1) * FX.W, h = FX.clamp(FX.num(S.h, 0.3), 0.05, 1) * FX.H;
  const dim = FX.clamp(FX.num(S.dim, 0.62), 0, 0.9), label = S.label ? String(S.label) : "";
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    const k = FX.smooth((s - t.inAt) / 0.5), out = s > t.exitAt ? 1 - FX.smooth((s - t.exitAt) / t.ex) : 1;
    const a = dim * k * out, grow = 1 + 1.6 * (1 - k);
    ctx.save();
    ctx.fillStyle = `rgba(6,7,9,${a})`; ctx.fillRect(0, 0, FX.W, FX.H);
    ctx.globalCompositeOperation = "destination-out";
    const rx = (w / 2) * grow, ry = (h / 2) * grow;
    const g = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
    g.addColorStop(0, "rgba(0,0,0,1)"); g.addColorStop(0.8, "rgba(0,0,0,1)"); g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.translate(c.x, c.y); ctx.scale(rx * 1.15, ry * 1.15); ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, 1, 0, 6.283); ctx.fill();
    ctx.restore();
    ctx.globalAlpha = 0.8 * k * out; ctx.strokeStyle = T.accent; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.ellipse(c.x, c.y, rx * 1.02, ry * 1.02, 0, 0, 6.283); ctx.stroke();
    if (label) {
      ctx.font = `700 34px ${UI.F.bold}`; ctx.fillStyle = "#FFFFFF"; ctx.textBaseline = "middle";
      const right = c.x + rx + 40 + UI.measure(label, 34) < FX.W - 40;
      ctx.textAlign = right ? "left" : "right";
      ctx.fillText(label, right ? c.x + rx + 40 : c.x - rx - 40, c.y);
    }
    ctx.globalAlpha = 1;
  });
};
