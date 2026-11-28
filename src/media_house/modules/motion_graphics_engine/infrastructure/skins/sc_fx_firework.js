/* sc_fx_firework: aerial shells burst in the upper frame.  Spec: {amount?, palette?, shells?: n,
   style?: "peony"|"willow"|"crackle"}
   Each shell rises as a thin glowing trail, bursts on its beat into a sphere of stars with short
   trails (additive light), the stars droop under gravity, fade, and (crackle) sparkle at their
   ends; willow stars hang long and gold.  The burst light briefly brightens the sky glow.
   For a finale, a big product, "it goes off".  Deterministic. */
SKINS.sc_fx_firework = (P, K, tl) => {
  const S = UI.spec, rnd = K.rng((P.seed || 7) + 751);
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.05, inAt: Math.max(0, UI.time().imp - 0.9) });
  const am = FX.amount(0.6), style = String(S.style || "peony"), dim = FX.clamp(FX.num(S.sky_dim, 1), 0, 1);
  const pal = FX.palette(["#FFD166", "#EF476F", "#4CC9F0", "#B5E48C", "#FFFFFF", "#C77DFF"]);
  const nShell = Math.max(1, Math.min(6, Math.round(FX.num(S.shells, 1 + am * 3))));
  const beats = FX.hits(t, nShell).slice(0, nShell);
  while (beats.length < nShell) beats.push(beats[beats.length - 1] + 0.5);
  const shells = beats.map((b, i) => {
    // left and right of the speaker in turn (the middle keeps the face clear)
    const x = FX.W * (i % 2 ? 0.68 + rnd() * 0.22 : 0.1 + rnd() * 0.22), y = FX.H * (0.16 + rnd() * 0.14);
    const col = pal[Math.floor(rnd() * pal.length)], col2 = pal[Math.floor(rnd() * pal.length)];
    const n = Math.round(70 + am * 70), stars = [];
    for (let j = 0; j < n; j++) {
      // a sphere seen from the side: uniform on the sphere, projected
      const th = rnd() * 6.283, ph = Math.acos(2 * rnd() - 1), v = (style === "willow" ? 620 : 820) * (0.85 + rnd() * 0.3);
      stars.push({ vx: Math.cos(th) * Math.sin(ph) * v, vy: Math.sin(th) * Math.sin(ph) * v * 0.9 - 40, c: j % 5 ? col : col2, cr: rnd() });
    }
    return { b, x, y, stars, life: style === "willow" ? 2.4 : 1.5 };
  });
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    /* light needs dark: the upper frame dims like a night sky while the shells burst */
    const dimK = FX.clamp((s - (beats[0] - 0.8)) / 0.5, 0, 1) * FX.clamp((t.exitAt + t.ex - s) / 0.6, 0, 1);
    if (dimK > 0) {
      const sky = ctx.createLinearGradient(0, 0, 0, FX.H * 0.75);
      sky.addColorStop(0, `rgba(4,6,14,${0.62 * dimK * dim})`); sky.addColorStop(1, "rgba(4,6,14,0)");
      ctx.fillStyle = sky; ctx.fillRect(0, 0, FX.W, FX.H * 0.75);
    }
    ctx.globalCompositeOperation = "lighter"; ctx.lineCap = "round";
    for (const sh of shells) {
      const rise = 0.7, u = s - sh.b;
      if (u < -rise) continue;
      if (u < 0) {                                   // the rising trail
        const k = 1 + u / rise, y = FX.H + 40 - (FX.H + 40 - sh.y) * FX.smooth(k);
        ctx.globalAlpha = 0.9; ctx.strokeStyle = "#FFE2A8"; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.moveTo(sh.x, y); ctx.lineTo(sh.x, y + 70); ctx.stroke();
        FX.glow(ctx, sh.x, y, 26, "rgba(255,230,170,.9)", 0.8);
        continue;
      }
      if (u > sh.life) continue;
      if (u < 0.25) FX.glow(ctx, sh.x, sh.y, 520, "rgba(255,235,200,.8)", 0.45 * (1 - u / 0.25));
      const fade = Math.pow(1 - u / sh.life, style === "willow" ? 0.8 : 1.3);
      for (const st of sh.stars) {
        const p = { x0: sh.x, y0: sh.y, vx: st.vx, vy: st.vy, k: style === "willow" ? 1.9 : 2.6, g: style === "willow" ? 260 : 380 };
        const q = FX.fly(p, u), q0 = FX.fly(p, Math.max(0, u - (style === "willow" ? 0.35 : 0.12)));
        const c = style === "willow" ? "#FFC46B" : st.c;
        ctx.globalAlpha = fade; ctx.strokeStyle = c; ctx.lineWidth = 4;
        ctx.beginPath(); ctx.moveTo(q0.x, q0.y); ctx.lineTo(q.x, q.y); ctx.stroke();
        FX.glow(ctx, q.x, q.y, 16, c, fade);
        if (style === "crackle" && u > 0.7 && ((Math.floor(u * 22 + st.cr * 7)) % 3 === 0)) FX.glow(ctx, q.x, q.y, 16, "#FFFFFF", fade);
      }
    }
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
  });
};
