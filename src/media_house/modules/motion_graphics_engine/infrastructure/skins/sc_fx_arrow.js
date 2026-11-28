/* sc_fx_arrow: a marker arrow draws itself onto a target.  Spec: {x?, y?, label?, from?:
   "left"|"right"|"top"|"bottom"}
   A thick curved stroke in the accent colour draws from the side toward the target (x, y), the
   head snaps on at the end, a ring pulses once around the target; optional label at the tail.
   Clean (no outline, no wobble).  For "hier", "genau dieser Preis", a detail on screen.
   Deterministic. */
SKINS.sc_fx_arrow = (P, K, tl) => {
  const S = UI.spec, T = UI.T;
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.01 });
  const c = FX.point(0.6, 0.5), from = String(S.from || (c.x > FX.W / 2 ? "left" : "right")), label = S.label ? String(S.label) : "";
  const off = { left: [-460, 160], right: [460, 160], top: [-160, -380], bottom: [160, 380] }[from] || [-460, 160];
  const x0 = c.x + off[0], y0 = c.y + off[1];
  const mx = (x0 + c.x) / 2 + off[1] * 0.35, my = (y0 + c.y) / 2 - off[0] * 0.2;
  const ex = c.x - (c.x - mx) * 0.12, ey = c.y - (c.y - my) * 0.12;     // stop short of the target
  const pt = (k) => ({ x: (1 - k) * (1 - k) * x0 + 2 * (1 - k) * k * mx + k * k * ex, y: (1 - k) * (1 - k) * y0 + 2 * (1 - k) * k * my + k * k * ey });
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    const k = FX.clamp((s - t.inAt) / 0.42, 0, 1), e = 1 - Math.pow(1 - k, 3);
    if (k <= 0) return;
    ctx.lineCap = "round"; ctx.lineJoin = "round"; ctx.strokeStyle = T.accent; ctx.lineWidth = 14;
    ctx.shadowColor = "rgba(0,0,0,.45)"; ctx.shadowBlur = 16; ctx.shadowOffsetY = 4;
    ctx.beginPath(); for (let i = 0; i <= 40; i++) { const q = pt((i / 40) * e); i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y); } ctx.stroke();
    if (k >= 1) {
      const a = pt(1), b = pt(0.94), ang = Math.atan2(a.y - b.y, a.x - b.x), L = 46;
      ctx.beginPath(); ctx.moveTo(a.x + Math.cos(ang) * 10, a.y + Math.sin(ang) * 10);
      ctx.lineTo(a.x - Math.cos(ang - 0.55) * L, a.y - Math.sin(ang - 0.55) * L);
      ctx.moveTo(a.x + Math.cos(ang) * 10, a.y + Math.sin(ang) * 10);
      ctx.lineTo(a.x - Math.cos(ang + 0.55) * L, a.y - Math.sin(ang + 0.55) * L); ctx.stroke();
      const u = s - t.inAt - 0.42;
      if (u < 0.6) { ctx.shadowBlur = 0; ctx.globalAlpha = 1 - u / 0.6; ctx.lineWidth = 6;
        ctx.beginPath(); ctx.arc(c.x, c.y, 30 + u * 140, 0, 6.283); ctx.stroke(); ctx.globalAlpha = 1; }
    }
    if (label && k > 0.3) {
      ctx.shadowBlur = 12; ctx.font = `800 44px ${UI.F.black}`; ctx.fillStyle = "#FFFFFF"; ctx.textBaseline = "middle";
      ctx.textAlign = x0 < c.x ? "right" : "left"; ctx.globalAlpha = FX.clamp((k - 0.3) / 0.3, 0, 1);
      ctx.fillText(label, x0 + (x0 < c.x ? -24 : 24), y0); ctx.globalAlpha = 1;
    }
    ctx.shadowBlur = 0; ctx.shadowOffsetY = 0;
  });
};
