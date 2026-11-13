/* matrix_board: the comparison of several products as a scoreboard: rows fly in alternately from
   both sides, numbers roll up, the best row is marked by a red marker band that draws across it
   and keeps pulsing. Big type: readable at phone size (the flat table was not). */
SKINS.matrix_board = (P, K, tl) => {
  const C = P.colors, c = P.content, R = K.rng(P.seed), T = K.timing(0.5), S = T.imp;
  if (P.full) K.ground(tl, S, T);
  const [head, ...body] = c.rows.length ? c.rows : [[""], []];
  const cols = head.length, nameW = 470, cellW = cols > 1 ? Math.min(300, Math.floor(900 / (cols - 1))) : 300;
  const W = nameW + cellW * (cols - 1) + 80, rowH = 112, hh = c.headline ? 110 : 20, H = hh + 90 + body.length * rowH + 40;
  const fit = K.fit(W + 80, H + 80, "center"), G = fit.g;
  const panel = K.div({ left: "40px", top: "40px", width: W + "px", height: H + "px" }, G);
  const plate = K.plate(panel, W, H, C.black, R, { r: 22, wob: 6, edge: 10, line: 7 });
  const marks = new Set((c.highlight || []).map((w) => w.toLowerCase()));
  let title = null;
  if (c.headline) {
    title = K.div({ left: "40px", top: "18px", width: (W - 80) + "px", fontFamily: K.font("display"), fontSize: "72px", letterSpacing: "4px", color: C.yellow,
      textTransform: "uppercase", whiteSpace: "nowrap" }, panel);
    title.textContent = c.headline;
  }
  const heads = head.slice(1).map((h, j) => {
    const e = K.div({ left: (40 + nameW + j * cellW) + "px", top: (hh) + "px", width: cellW + "px", textAlign: "center", fontFamily: K.font("body"), fontSize: "28px",
      letterSpacing: "4px", color: "#b9bec5", textTransform: "uppercase", whiteSpace: "nowrap" }, panel);
    e.textContent = h; return e;
  });
  const rule = K.div({ left: "40px", top: (hh + 50) + "px", width: (W - 80) + "px", height: "5px", background: C.white, opacity: 0.35, transformOrigin: "0 50%" }, panel);
  const rows = body.map((r, i) => {
    const y = hh + 70 + i * rowH, best = marks.has((r[0] || "").toLowerCase());
    const row = K.div({ left: "0px", top: y + "px", width: W + "px", height: rowH + "px" }, panel);
    let band = null;
    if (best) band = K.marker(row, 14, 10, W - 28, rowH - 20, C.red, R);
    const cells = r.map((t, j) => {
      const e = K.div(j === 0
        ? { left: "40px", top: "14px", width: (nameW - 20) + "px", fontFamily: K.font("heavy"), fontSize: "62px", lineHeight: "84px", color: C.white, whiteSpace: "nowrap" }
        : { left: (40 + nameW + (j - 1) * cellW) + "px", top: "14px", width: cellW + "px", textAlign: "center", fontFamily: K.font("heavy"), fontSize: "60px", lineHeight: "84px",
            color: best ? C.yellow : "#e7e9ec", whiteSpace: "nowrap" }, row);
      e.textContent = t; return e;
    });
    return { row, band, cells, best, i, texts: r };
  });
  tl.set(panel, { y: 80, scale: 0.9, opacity: 0, transformOrigin: "50% 50%" }, 0);
  tl.to(panel, { y: 0, scale: 1, opacity: 1, duration: 0.4, ease: "back.out(1.6)" }, Math.max(0, S - 0.25));
  if (title) { tl.set(title, { x: -60, opacity: 0 }, 0); tl.to(title, { x: 0, opacity: 1, duration: 0.3, ease: "power3.out" }, S + 0.05); }
  tl.set(rule, { scaleX: 0 }, 0); tl.to(rule, { scaleX: 1, duration: 0.5, ease: "power3.out" }, S + 0.1);
  heads.forEach((h, j) => { tl.set(h, { y: -20, opacity: 0 }, 0); tl.to(h, { y: 0, opacity: 1, duration: 0.25, ease: "back.out(2)" }, S + 0.15 + j * 0.06); });
  rows.forEach((r) => {
    const t = S + 0.3 + r.i * 0.12, dir = r.i % 2 ? 1 : -1;
    tl.set(r.row, { x: dir * 220, opacity: 0 }, 0);
    tl.to(r.row, { x: 0, opacity: 1, duration: 0.32, ease: "back.out(1.7)" }, t);
    r.cells.forEach((cell, j) => { if (j > 0 && /^[\d.,]+\s?\S{0,4}$/.test(r.texts[j])) K.count(tl, cell, r.texts[j], t + 0.05, 0.6); });
    if (r.band) {
      tl.set(r.band, { scaleX: 0 }, 0);
      tl.to(r.band, { scaleX: 1, duration: 0.45, ease: "power3.out" }, S + 0.3 + body.length * 0.12 + 0.2);
      K.alive(tl, r.band, { opacity: 0.6 }, S + 1.3 + body.length * 0.12, T.exitAt, 0.6);
      tl.to(r.row, { scale: 1.035, duration: 0.18, yoyo: true, repeat: 1, ease: "power2.out", transformOrigin: "50% 50%" }, S + 0.3 + body.length * 0.12 + 0.5);
    }
    tl.to(r.row, { x: -dir * 260, opacity: 0, duration: T.ex * 0.7, ease: "power2.in" }, T.exitAt + r.i * 0.04);
  });
  K.alive(tl, panel, { y: -4, rotation: 0.4 }, S + 1.0, T.exitAt, 1.0);
  K.boil(tl, plate.all.map((el) => ({ el, variants: plate.variants })), S + 0.5, T.exitAt, 0.14);
  tl.to(panel, { y: 90, opacity: 0, scale: 0.94, duration: T.ex, ease: "power2.in" }, T.exitAt + 0.04);
};
