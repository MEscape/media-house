/* sc_fx_money_rain: banknotes rain over the footage.  Spec: {amount?, style?: "usd"|"eur", denominations?: [..],
   currency?: "$", side?: "both"|"left"|"right", clear_center?: true}
   style "usd" (default): stylised US dollar notes: cream margin, light-green field with guilloche lines, a "$"
   medallion, 1/5/20/50/100 in the corners (no real note design).  style "eur": the coloured euro-like notes.
   Generic stylised notes printed on both sides (colour field, guilloche lines, medallion, value,
   currency sign; no real note design), three depth layers (far = small, slow, dimmer), each note
   tumbles in 3D (flips over its long axis), sways and drifts down.  The middle of the frame (the
   speaker) gets only a few small far notes unless clear_center is false.  Starts dense at the
   impact, thins out, the last notes leave the frame bottom.  Deterministic. */
SKINS.sc_fx_money_rain = (P, K, tl) => {
  const S = UI.spec, rnd = K.rng((P.seed || 7) + 311);
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.05, inAt: Math.max(0, UI.time().imp - 0.35) });
  const usd = String(S.style || "usd") !== "eur";
  const am = FX.amount(0.6), cur = String(S.currency || (usd ? "$" : "€")), clear = S.clear_center !== false;
  const dens = (Array.isArray(S.denominations) && S.denominations.length ? S.denominations : usd ? [1, 5, 20, 50, 100] : [50, 100, 200, 20]).map(String);
  const COL = { "5": ["#7F8C99", "#C9D1D8"], "10": ["#B5484B", "#EBA9A8"], "20": ["#3F67AA", "#A9C2EA"], "50": ["#CF7425", "#F6C894"],
    "100": ["#2F8A4B", "#A4DCB0"], "200": ["#C9A12C", "#F4E2A0"], "500": ["#7E4C9B", "#D0B2E2"] };
  const side = String(S.side || "both");
  const x0 = side === "left" ? 0 : side === "right" ? FX.W * 0.45 : 0, x1 = side === "left" ? FX.W * 0.55 : FX.W;
  const tall = Math.max(1, FX.H / FX.W), n = Math.round((16 + am * 44) * (0.6 + 0.5 * tall)), notes = [];
  const start = Math.max(0, t.imp - 0.35), fall = t.exitAt - start;
  for (let i = 0; i < n; i++) {
    const r = rnd();
    let z = r < 0.3 ? 0.5 : r < 0.7 ? 0.75 : 1.0;                       // depth layer
    let x = x0 + rnd() * (x1 - x0);
    // keep the speaker's face free: near notes in the middle third move out to the sides
    if (clear && z > 0.6 && x > FX.W * 0.36 && x < FX.W * 0.64) x = x < FX.W / 2 ? x - FX.W * 0.24 : x + FX.W * 0.24;
    const d = dens[Math.floor(rnd() * dens.length)];
    notes.push({ z, d, c: COL[d] || COL["100"], v: (330 + rnd() * 240) * (0.6 + z * 0.5), x, sway: 25 + rnd() * 70, ws: 1.1 + rnd() * 1.4,
      ph: rnd() * 6.28, rot: (rnd() - 0.5) * 1.2, rs: (rnd() - 0.5) * 1.6, flip: 2.5 + rnd() * 4,
      s0: start + Math.pow(rnd(), 1.6) * fall * 0.7, y0: -110 - rnd() * 150 });
    // the first wave is already in the air over the WHOLE height at the impact (a tall frame
    // must not fill from the top down), the rest enters from above
    if (i < n * 0.55) { const m = notes[notes.length - 1]; m.s0 = start; m.y0 = -60 + rnd() * FX.H * 0.95; }
  }
  notes.sort((a, b) => a.z - b.z);                                        // far first
  function printUsd(n2, w, h, back) {
    const rr = (x, y, ww, hh, r) => FX.rrect(ctx, x, y, ww, hh, r);
    rr(-w / 2, -h / 2, w, h, h * 0.05); ctx.fillStyle = "#e4edd0"; ctx.fill();                   // cream margin
    const iw = w * 0.93, ih = h * 0.82, g1 = ctx.createLinearGradient(-iw / 2, -ih / 2, iw / 2, ih / 2);
    g1.addColorStop(0, back ? "#4f9a5b" : "#9fcf93"); g1.addColorStop(0.5, back ? "#3d8449" : "#82bb78"); g1.addColorStop(1, back ? "#4f9a5b" : "#9fcf93");
    rr(-iw / 2, -ih / 2, iw, ih, h * 0.04); ctx.fillStyle = g1; ctx.fill();
    ctx.save(); ctx.clip();
    ctx.strokeStyle = "rgba(20,70,35,.28)"; ctx.lineWidth = Math.max(0.8, h * 0.012);
    for (let k = 0; k < 9; k++) {                                                              // guilloche lines
      ctx.beginPath();
      for (let x = -iw / 2; x <= iw / 2; x += iw / 48) {
        const y = -ih * 0.42 + k * ih * 0.105 + Math.sin((x / iw) * 16 + k * 0.9) * ih * 0.045;
        x === -iw / 2 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.stroke();
    }
    ctx.restore();
    ctx.lineWidth = Math.max(1.5, h * 0.03); ctx.strokeStyle = "#245c34"; rr(-iw / 2, -ih / 2, iw, ih, h * 0.04); ctx.stroke();
    ctx.lineWidth = Math.max(1, h * 0.012); rr(-iw / 2 + h * 0.07, -ih / 2 + h * 0.07, iw - h * 0.14, ih - h * 0.14, h * 0.03); ctx.stroke();
    ctx.beginPath(); ctx.ellipse(0, 0, h * 0.32, h * 0.36, 0, 0, 6.283); ctx.fillStyle = "#eaf2d9"; ctx.fill();
    ctx.lineWidth = Math.max(1.5, h * 0.025); ctx.stroke();
    ctx.fillStyle = "#245c34"; ctx.textBaseline = "middle"; ctx.textAlign = "center";
    ctx.font = `800 ${Math.round(h * 0.42)}px ${UI.F.black}`; ctx.fillText(cur, 0, h * 0.03);
    ctx.font = `800 ${Math.round(h * 0.25)}px ${UI.F.black}`;
    ctx.textAlign = "left"; ctx.fillText(n2.d, -iw / 2 + h * 0.14, -ih / 2 + h * 0.22);
    ctx.textAlign = "right"; ctx.fillText(n2.d, iw / 2 - h * 0.14, ih / 2 - h * 0.22);
    ctx.beginPath(); ctx.arc(-iw * 0.34, 0, h * 0.12, 0, 6.283); ctx.arc(iw * 0.34, 0, h * 0.12, 0, 6.283);
    ctx.fillStyle = "rgba(234,242,217,.55)"; ctx.fill();
  }
  function print(n2, w, h, back) {
    if (usd) return printUsd(n2, w, h, back);
    const [c0, c1] = n2.c;
    const g = ctx.createLinearGradient(-w / 2, -h / 2, w / 2, h / 2);
    g.addColorStop(0, back ? c0 : c1); g.addColorStop(0.5, back ? c1 : c0); g.addColorStop(1, back ? c0 : c1);
    FX.rrect(ctx, -w / 2, -h / 2, w, h, h * 0.07); ctx.fillStyle = g; ctx.fill();
    ctx.save(); ctx.clip();
    ctx.strokeStyle = "rgba(255,255,255,.22)"; ctx.lineWidth = Math.max(0.8, h * 0.012);
    for (let k = 0; k < 6; k++) {                                         // guilloche lines
      ctx.beginPath();
      for (let x = -w / 2; x <= w / 2; x += w / 40) {
        const y = -h * 0.3 + k * h * 0.12 + Math.sin((x / w) * 12 + k) * h * 0.05;
        x === -w / 2 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      ctx.stroke();
    }
    ctx.restore();
    ctx.lineWidth = Math.max(1, h * 0.035); ctx.strokeStyle = "rgba(255,255,255,.7)";
    FX.rrect(ctx, -w / 2 + h * 0.07, -h / 2 + h * 0.07, w - h * 0.14, h * 0.86, h * 0.05); ctx.stroke();
    ctx.fillStyle = "rgba(255,255,255,.95)"; ctx.textBaseline = "middle";
    const mx = back ? -w * 0.22 : w * 0.2;
    ctx.beginPath(); ctx.arc(mx, 0, h * 0.27, 0, 6.283); ctx.fillStyle = "rgba(255,255,255,.3)"; ctx.fill();
    ctx.fillStyle = "rgba(255,255,255,.95)";
    ctx.font = `800 ${Math.round(h * 0.34)}px ${UI.F.black}`; ctx.textAlign = "center"; ctx.fillText(cur, mx, h * 0.02);
    ctx.font = `800 ${Math.round(h * 0.4)}px ${UI.F.black}`; ctx.textAlign = back ? "right" : "left";
    ctx.fillText(n2.d, back ? w / 2 - h * 0.16 : -w / 2 + h * 0.16, -h * 0.14);
    ctx.font = `700 ${Math.round(h * 0.19)}px ${UI.F.bold}`; ctx.textAlign = back ? "left" : "right";
    ctx.fillText(n2.d, back ? -w / 2 + h * 0.16 : w / 2 - h * 0.14, h * 0.28);
  }
  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, FX.W, FX.H);
    for (const m of notes) {
      const u = s - m.s0;
      if (u < 0) continue;
      const y = m.y0 + m.v * u, x = m.x + Math.sin(u * m.ws + m.ph) * m.sway;
      if (y > FX.H + 140) continue;
      const w = (usd ? 236 : 176) * m.z * tall ** 0.5, h = (usd ? 100 : 84) * m.z * tall ** 0.5, fl = Math.cos(u * m.flip + m.ph);
      ctx.save(); ctx.translate(x, y); ctx.rotate(m.rot + Math.sin(u * 1.3 + m.ph) * 0.45 + m.rs * u * 0.3);
      ctx.scale(1, Math.max(0.08, Math.abs(fl)));
      ctx.globalAlpha = m.z < 0.6 ? 0.6 : m.z < 0.9 ? 0.88 : 1;
      if (m.z >= 1) { ctx.shadowColor = "rgba(0,0,0,.32)"; ctx.shadowBlur = 12; ctx.shadowOffsetY = 7; }
      print(m, w, h, fl < 0);
      // the turning sheet catches the light: brighter as it faces the camera
      ctx.shadowColor = "transparent"; ctx.globalAlpha = 0.18 * (1 - Math.abs(fl)); ctx.fillStyle = "#000";
      FX.rrect(ctx, -w / 2, -h / 2, w, h, h * 0.07); ctx.fill();
      ctx.restore();
    }
    ctx.globalAlpha = 1;
  });
};
