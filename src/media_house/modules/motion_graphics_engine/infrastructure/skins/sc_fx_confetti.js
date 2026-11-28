/* sc_fx_confetti: two confetti cannons fire from the lower corners.  Spec: {amount?, palette?,
   from?: "both"|"left"|"right"}
   Paper chips and curled streamers leave the cannons on the impact, rise, slow down by air drag
   and flutter down (each chip turns over: its width follows a cosine, the back is darker).
   A celebration: a finale, a goal reached, a winner.  Deterministic. */
SKINS.sc_fx_confetti = (P, K, tl) => {
  const S = UI.spec, rnd = K.rng((P.seed || 7) + 577);
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.03, inAt: Math.max(0, UI.time().imp - 0.08) });
  const am = FX.amount(0.6), pal = FX.palette(["#F4DE19", "#FF4D6D", "#3DDC84", "#4CC3FF", "#FFFFFF", "#FF9F1C", "#B98CFF"]);
  const from = String(S.from || "both"), guns = [];
  if (from !== "right") guns.push({ x: -20, y: FX.H + 20, dir: -1.05 });
  if (from !== "left") guns.push({ x: FX.W + 20, y: FX.H + 20, dir: -Math.PI + 1.05 });
  const per = Math.round(60 + am * 140), bits = [];
  guns.forEach((gn, gi) => {
    for (let i = 0; i < per; i++) {
      const a = gn.dir + (rnd() - 0.5) * 0.55, v = 1500 + rnd() * 1500;
      const ribbon = rnd() < 0.18;
      bits.push({ p: { x0: gn.x, y0: gn.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, k: 2.6 + rnd() * 1.4, g: 900 },
        d: rnd() * 0.22 + gi * 0.04, w: ribbon ? 8 : 14 + rnd() * 10, h: ribbon ? 46 + rnd() * 30 : 8 + rnd() * 6, ribbon,
        col: pal[Math.floor(rnd() * pal.length)], fl: 6 + rnd() * 10, ph: rnd() * 6.28, rot: rnd() * 6.28, rs: (rnd() - 0.5) * 9,
        sway: 20 + rnd() * 50 });
    }
  });
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    for (const b of bits) {
      const u = s - t.imp - b.d;
      if (u < 0) continue;
      const q = FX.fly(b.p, u);
      const x = q.x + Math.sin(u * 2.4 + b.ph) * b.sway * Math.min(1, u);
      if (q.y > FX.H + 60 && u > 0.5) continue;
      const fl = Math.cos(u * b.fl + b.ph);
      ctx.save(); ctx.translate(x, q.y); ctx.rotate(b.rot + b.rs * u);
      ctx.scale(Math.max(0.1, Math.abs(fl)), 1);
      ctx.fillStyle = b.col; ctx.globalAlpha = fl >= 0 ? 1 : 0.72;
      if (b.ribbon) {
        ctx.beginPath(); ctx.moveTo(-b.w / 2, -b.h / 2);
        ctx.bezierCurveTo(b.w * 2, -b.h / 6, -b.w * 2, b.h / 6, -b.w / 2, b.h / 2);
        ctx.lineWidth = b.w * 0.7; ctx.strokeStyle = b.col; ctx.stroke();
      } else ctx.fillRect(-b.w / 2, -b.h / 2, b.w, b.h);
      ctx.restore();
    }
    ctx.globalAlpha = 1;
  });
};
