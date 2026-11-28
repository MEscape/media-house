/* sc_fx_delivery: a parcel is delivered.  Spec: {amount?, y?, from?: "left"|"right", bell?: true|false}
   A stylised delivery van (own drawing, no brand) races along the floor band with motion lines
   and a dust trail, slows down, a parcel hops out of its side door and lands with a bounce, the
   van drives off; then a doorbell icon rings above the parcel (swing + sound arcs).  The face
   stays free: everything happens in the lower quarter.  For "wird direkt nach Hause geliefert",
   "das Paket kommt", "Lieferung".  Deterministic (closed-form motion, no randomness except seeded
   dust). */
SKINS.sc_fx_delivery = (P, K, tl) => {
  const S = UI.spec, T = UI.T;
  const { ctx, t } = FX.layer(tl, { fadeIn: 0.01 });
  const W = FX.W, H = FX.H, rnd = K.rng(77);
  const floor = FX.clamp(FX.num(S.y, 0.9), 0.75, 0.97) * H;
  const ltr = String(S.from || "left") !== "right", dir = ltr ? 1 : -1;
  const bell = S.bell !== false;
  const drop = ltr ? W * 0.74 : W * 0.26;           // where the parcel lands
  const tIn = t.inAt, tStop = tIn + 0.85, tHop = tStop + 0.12, tLand = tHop + 0.45, tGo = tLand + 0.25;
  const tBell = tLand + 0.35;
  const vanW = 410, vanH = 210;
  /* van x (centre) over time: rush in, ease to a stop beside the drop, then accelerate away */
  const startX = ltr ? -vanW : W + vanW, stopX = drop - dir * 40;
  const vanX = (s) => {
    if (s < tIn) return startX;
    if (s < tStop) { const k = (s - tIn) / (tStop - tIn), e = 1 - Math.pow(1 - k, 3); return startX + (stopX - startX) * e; }
    if (s < tGo) return stopX;
    const u = s - tGo; return stopX + dir * (420 * u * u + 120 * u);
  };
  const dust = Array.from({ length: 26 }, () => ({ dx: rnd() * 120, dy: rnd() * 30, r: 14 + rnd() * 26, d: rnd() * 0.5 }));

  function van(x, y, lean) {
    ctx.save(); ctx.translate(x, y); ctx.scale(dir, 1); ctx.rotate(lean);
    ctx.shadowColor = "rgba(0,0,0,.45)"; ctx.shadowBlur = 22; ctx.shadowOffsetY = 8;
    /* body: box + cab, warm white with the channel accent stripe */
    ctx.fillStyle = "#F4F1EA";
    FX.rrect(ctx, -vanW / 2, -vanH, vanW * 0.68, vanH - 26, 16); ctx.fill();
    ctx.beginPath(); ctx.moveTo(vanW * 0.18, -vanH + 34); ctx.lineTo(vanW * 0.36, -vanH + 34);
    ctx.quadraticCurveTo(vanW / 2, -vanH * 0.55, vanW / 2, -60); ctx.lineTo(vanW / 2, -26); ctx.lineTo(vanW * 0.18, -26); ctx.closePath(); ctx.fill();
    ctx.shadowBlur = 0; ctx.shadowOffsetY = 0;
    ctx.fillStyle = T.accent; ctx.fillRect(-vanW / 2, -vanH * 0.52, vanW * 0.68, 18);
    /* window, door line, parcel icon on the side */
    ctx.fillStyle = "#26323A"; ctx.beginPath(); ctx.moveTo(vanW * 0.22, -vanH + 46); ctx.lineTo(vanW * 0.35, -vanH + 46);
    ctx.quadraticCurveTo(vanW * 0.45, -vanH * 0.62, vanW * 0.46, -vanH * 0.5); ctx.lineTo(vanW * 0.22, -vanH * 0.5); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = "rgba(0,0,0,.18)"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(-vanW * 0.02, -vanH + 10); ctx.lineTo(-vanW * 0.02, -30); ctx.stroke();
    ctx.fillStyle = "#B98A55"; FX.rrect(ctx, -vanW * 0.36, -vanH * 0.42, 70, 52, 6); ctx.fill();
    ctx.fillStyle = "rgba(0,0,0,.22)"; ctx.fillRect(-vanW * 0.36 + 31, -vanH * 0.42, 8, 52);
    /* wheels */
    for (const wx of [-vanW * 0.3, vanW * 0.3]) {
      ctx.fillStyle = "#15181B"; ctx.beginPath(); ctx.arc(wx, -22, 30, 0, 6.283); ctx.fill();
      ctx.fillStyle = "#9AA3AA"; ctx.beginPath(); ctx.arc(wx, -22, 12, 0, 6.283); ctx.fill();
    }
    ctx.restore();
  }
  function parcel(x, y, rot, sc) {
    ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.scale(sc, sc);
    ctx.shadowColor = "rgba(0,0,0,.5)"; ctx.shadowBlur = 18; ctx.shadowOffsetY = 6;
    ctx.fillStyle = "#C39360"; FX.rrect(ctx, -62, -96, 124, 96, 8); ctx.fill();
    ctx.shadowBlur = 0; ctx.shadowOffsetY = 0;
    ctx.fillStyle = "#A9774A"; ctx.fillRect(-62, -96, 124, 20);
    ctx.fillStyle = "rgba(255,255,255,.75)"; ctx.fillRect(-8, -96, 16, 96);
    ctx.fillStyle = "#F4F1EA"; FX.rrect(ctx, 18, -60, 34, 24, 3); ctx.fill();
    ctx.restore();
  }
  function bellIcon(x, y, swing, a) {
    ctx.save(); ctx.globalAlpha = a; ctx.translate(x, y); ctx.rotate(swing);
    ctx.shadowColor = "rgba(0,0,0,.45)"; ctx.shadowBlur = 16;
    ctx.fillStyle = T.accent; ctx.beginPath(); ctx.moveTo(-42, 30); ctx.quadraticCurveTo(-40, -44, 0, -48);
    ctx.quadraticCurveTo(40, -44, 42, 30); ctx.lineTo(52, 40); ctx.lineTo(-52, 40); ctx.closePath(); ctx.fill();
    ctx.beginPath(); ctx.arc(0, 50, 12, 0, 6.283); ctx.fill(); ctx.beginPath(); ctx.arc(0, -52, 8, 0, 6.283); ctx.fill();
    ctx.restore(); ctx.globalAlpha = 1;
  }

  FX.drive(tl, t.d, (s) => {
    ctx.clearRect(0, 0, W, H);
    const x = vanX(s), moving = s < tStop || s > tGo;
    const speed = s < tStop ? 1 - (s - tIn) / (tStop - tIn) : s > tGo ? Math.min(1, (s - tGo) * 1.6) : 0;
    /* motion lines and dust behind the van */
    if (moving && s >= tIn) {
      ctx.strokeStyle = "rgba(255,255,255,.55)"; ctx.lineWidth = 5; ctx.lineCap = "round";
      for (let i = 0; i < 4; i++) {
        const yy = floor - 40 - i * 34, len = 90 + 90 * speed;
        ctx.globalAlpha = 0.6 * speed; ctx.beginPath(); ctx.moveTo(x - dir * (vanW / 2 + 20 + i * 18), yy); ctx.lineTo(x - dir * (vanW / 2 + 20 + i * 18 + len), yy); ctx.stroke();
      }
      ctx.globalAlpha = 1;
    }
    for (const d of dust) {
      const age = s - tStop + 0.35 - d.d;
      const a = FX.life(age, 0.1, 0.9, 0.6) * 0.32;
      if (a > 0) { ctx.fillStyle = `rgba(214,200,180,${a})`; ctx.beginPath(); ctx.arc(stopX - dir * (vanW / 2 + d.dx + age * 60), floor - 12 - d.dy - age * 20, d.r * (1 + age), 0, 6.283); ctx.fill(); }
    }
    /* the parcel: hops from the side door, lands with a squash, settles */
    if (s >= tHop) {
      const u = Math.min(1, (s - tHop) / (tLand - tHop));
      const px = stopX - dir * 30 + (drop + dir * 60 - (stopX - dir * 30)) * u;
      const py = floor - 70 + (0 - 4 * 160 * u * (1 - u)) + 70 * u;
      const land = s - tLand, sq = land > 0 && land < 0.3 ? 1 - 0.12 * Math.sin((land / 0.3) * Math.PI) : 1;
      parcel(px, py, u < 1 ? dir * (1 - u) * 0.5 : 0, sq);
    }
    if (s < t.exitAt + 0.5) van(x, floor, s < tStop ? -dir * 0.02 * speed : s > tGo ? dir * 0.015 * speed : 0);
    /* the doorbell: rings twice above the parcel */
    if (bell && s >= tBell) {
      const u = s - tBell, a = FX.life(u, 0.12, t.exitAt - tBell + 0.3, 0.25);
      const swing = Math.sin(u * 22) * 0.35 * Math.exp(-u * 1.6);
      const bx = drop + dir * 60, by = floor - 230;
      bellIcon(bx, by, swing, a);
      ctx.strokeStyle = T.accent; ctx.lineWidth = 6; ctx.lineCap = "round";
      for (let k = 0; k < 2; k++) {
        const ring = (u * 1.7 + k * 0.5) % 1, ra = a * (1 - ring) * 0.9;
        if (ra <= 0) continue;
        ctx.globalAlpha = ra;
        for (const side of [-1, 1]) { ctx.beginPath(); ctx.arc(bx, by, 70 + ring * 60, side > 0 ? -0.6 : Math.PI - 0.6, side > 0 ? 0.6 : Math.PI + 0.6); ctx.stroke(); }
      }
      ctx.globalAlpha = 1;
    }
  });
};
