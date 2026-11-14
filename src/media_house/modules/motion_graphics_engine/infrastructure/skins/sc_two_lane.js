/* sc_two_lane: two timelines set against each other ("before" vs "now"), full screen. Spec:
   {lanes: [{label, events: [{date, text}]}], active?: <lane index, default last>, strike?: {lane, text},
    title?, eyebrow?, beats?}
   Each lane is a glass band: label column left, a track with evenly spaced stations (date above,
   text below).  Lanes build station by station on the beats, the track fills behind them; the
   struck event gets a red rule, then the active lane takes the light and the other steps back. */
SKINS.sc_two_lane = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };   // from-state holds until the tween starts
  const wrap = (s, size, fam, maxW, tr) => {
    const words = String(s || "").split(/\s+/).filter(Boolean), lines = [];
    let cur = "";
    for (const w of words) { const nx = cur ? cur + " " + w : w; if (cur && UI.measure(nx, size, fam, tr) > maxW) { lines.push(cur); cur = w; } else cur = nx; }
    if (cur) lines.push(cur);
    return lines;
  };
  const setType = (s, maxW, max, min, maxLines, fam, tr) => {
    let size = max, lines = wrap(s, size, fam, maxW, tr);
    while (size > min && (lines.length > maxLines || lines.some((l) => UI.measure(l, size, fam, tr) > maxW))) { size -= 1; lines = wrap(s, size, fam, maxW, tr); }
    return { size, lines };
  };
  const low = (s) => String(s || "").toLocaleLowerCase("de").trim();

  const lanes = (S.lanes || []).filter((l) => l && Array.isArray(l.events)).slice(0, 3);
  const nL = Math.max(1, lanes.length);
  const active = Number.isInteger(S.active) && S.active >= 0 && S.active < lanes.length ? S.active : lanes.length - 1;
  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 50%" }, root);

  /* header (optional) */
  const X = 136, W = 1920 - X * 2;
  let top = 0, head = [];
  if (S.title || S.eyebrow) {
    let y = 96;
    if (S.eyebrow) { head.push(UI.label(cam, S.eyebrow, X, y, { size: 22, color: T.accent })); y += 40; }
    if (S.title) { const ts = UI.fitSize(String(S.title), W, 60, 34, UI.F.bold); head.push(UI.text(cam, S.title, { left: X + "px", top: y + "px", fontSize: ts + "px", letterSpacing: "-0.01em" })); y += ts * 1.15; }
    top = y + 40;
  }
  const gap = 32, availH = 1080 - 96 - (top || 96);
  const laneH = Math.min(nL === 1 ? 340 : 264, Math.floor((availH - gap * (nL - 1)) / nL));
  const y0 = top ? top : Math.round((1080 - (laneH * nL + gap * (nL - 1))) / 2);

  /* geometry inside a lane */
  const labW = 360, trackL = labW + 24, trackR = W - 56, trackW = trackR - trackL;
  const laneEls = lanes.map((ln, li) => {
    const isAct = li === active, y = y0 + li * (laneH + gap);
    const n = Math.max(1, ln.events.length), colW = (W - 56 - labW - 24) / n, textW = Math.min(380, colW - 28);
    const hasDate = ln.events.some((e) => e && e.date);
    const fam = isAct ? UI.F.bold : UI.F.regular;
    /* type every event first: the lane's block (date, node, text) is centred vertically */
    const maxLines = Math.max(1, Math.min(3, Math.floor((laneH - 140) / 36)));
    const types = ln.events.map((e) => setType(String((e && e.text) || ""), textW, 34, 18, maxLines, fam));
    const tSize = Math.min(...types.map((x) => x.size), 34);
    const typesU = ln.events.map((e) => setType(String((e && e.text) || ""), textW, tSize, 16, maxLines, fam));
    const tLines = Math.max(1, ...typesU.map((x) => x.lines.length)), tLh = Math.round(tSize * 1.25);
    const dateH = hasDate ? 52 : 0, blockH = dateH + 20 + 26 + tLines * tLh;
    const nodeY = Math.round((laneH - blockH) / 2 + dateH + 10);
    const pnl = UI.panel(cam, X, y, W, laneH, { r: 20, bg: isAct ? "rgba(26,27,32,.92)" : "rgba(20,21,25,.78)" });
    const lit = UI.el({ left: "0px", top: "24px", width: "4px", height: (laneH - 48) + "px", borderRadius: "2px", background: isAct ? T.accent : "rgba(255,255,255,.22)", transformOrigin: "50% 0" }, pnl);
    const lt = setType(String(ln.label || "").toUpperCase(), labW - 76, 34, 18, 3, UI.F.bold, 0.1), llh = Math.round(lt.size * 1.25);
    const lab = UI.el({ left: "40px", top: (nodeY - llh * lt.lines.length / 2 - 2) + "px", width: (labW - 60) + "px", height: (llh * lt.lines.length) + "px" }, pnl);
    lt.lines.forEach((l, j) => UI.text(lab, l, { left: "0px", top: (j * llh) + "px", fontSize: lt.size + "px", lineHeight: llh + "px", letterSpacing: "0.1em",
      color: isAct ? T.ink : T.ink2 }));
    UI.el({ left: labW + "px", top: "28px", width: "1px", height: (laneH - 56) + "px", background: T.line2 }, pnl);
    const track = UI.el({ left: trackL + "px", top: (nodeY - 1) + "px", width: trackW + "px", height: "2px", background: "rgba(255,255,255,.12)", transformOrigin: "0 50%" }, pnl);
    const fill = UI.el({ left: trackL + "px", top: (nodeY - 1.5) + "px", width: trackW + "px", height: "3px", borderRadius: "2px", background: isAct ? T.accent : "rgba(255,255,255,.55)", transformOrigin: "0 50%" }, pnl);
    const tTop = nodeY + 36;
    const ev = ln.events.map((e, i) => {
      const cx = trackL + colW * (i + 0.5);
      const g = UI.el({ left: "0px", top: "0px", width: W + "px", height: laneH + "px" }, pnl);
      const node = UI.el({ left: (cx - 10) + "px", top: (nodeY - 10) + "px", width: "20px", height: "20px", borderRadius: "50%", boxSizing: "border-box",
        background: isAct ? T.accent : "#2A2C33", border: isAct ? "none" : "2px solid rgba(255,255,255,.55)", boxShadow: isAct ? `0 0 0 6px ${T.accent}2E, 0 0 24px ${T.accent}55` : "none" }, g);
      let dateEl = null;
      if (e.date) {
        const ds = UI.fitSize(String(e.date), colW - 16, 34, 18, UI.F.bold);
        dateEl = UI.text(g, e.date, { left: (cx - colW / 2) + "px", width: colW + "px", textAlign: "center", top: (nodeY - 30 - ds) + "px", fontSize: ds + "px",
          color: isAct ? T.accent : T.ink2, fontVariantNumeric: "tabular-nums", letterSpacing: "0.01em" });
      }
      const ty = typesU[i], lh = tLh;
      const lines = ty.lines.map((s, k) => {
        const w = UI.measure(s, ty.size, isAct ? UI.F.bold : UI.F.regular);
        const el = UI.text(g, s, { left: (cx - textW / 2) + "px", width: textW + "px", textAlign: "center", top: (tTop + k * lh) + "px", fontSize: ty.size + "px",
          lineHeight: lh + "px", fontFamily: isAct ? UI.F.bold : UI.F.regular, color: isAct ? T.ink : T.ink2 });
        return { el, w, y: tTop + k * lh + lh * 0.55 };
      });
      return { g, node, dateEl, lines, cx, text: e.text, size: ty.size };
    });
    return { pnl, lit, lab, track, fill, ev, isAct, colW, hasDate, nodeY };
  });

  /* strike target */
  let strike = null;
  if (S.strike && S.strike.text != null) {
    const li = Number.isInteger(S.strike.lane) ? S.strike.lane : 0, L = laneEls[li];
    if (L) {
      const q = low(S.strike.text);
      let ei = L.ev.findIndex((e) => low(e.text) === q);
      if (ei < 0) ei = L.ev.findIndex((e) => low(e.text).includes(q) || (q && q.includes(low(e.text))));
      if (ei >= 0) strike = { L, e: L.ev[ei], li, ei };
    }
  }

  /* ---------- choreography ---------- */
  FT(cam, { scale: 1 }, { scale: 1.04, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + 0.05 + i * 0.08, "rise", { d: 0.6, dy: 14 }));
  const total = laneEls.reduce((a, L) => a + L.ev.length, 0);
  const first = t.inAt + 0.45 + head.length * 0.08 + laneEls.length * 0.1;
  const bt = UI.beats(Math.max(1, total), first, t.exitAt - 1.1);
  let k = 0;
  laneEls.forEach((L, li) => {
    const at = t.inAt + 0.1 + li * 0.1 + head.length * 0.08;
    UI.enter(tl, L.pnl, at, "rise", { d: 0.65, dy: 24 });
    FT(L.lit, { scaleY: 0 }, { scaleY: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, at + 0.15);
    UI.enter(tl, L.lab, at + 0.18, "mask", { d: 0.55 });
    FT(L.track, { scaleX: 0 }, { scaleX: 1, duration: 0.9, ease: "expo.out", immediateRender: false }, at + 0.2);
    tl.set(L.fill, { scaleX: 0 }, 0);
    L.start = bt[Math.min(k, bt.length - 1)];
    L.ev.forEach((e, i) => {
      const b = bt[Math.min(k++, bt.length - 1)];
      e.at = b;
      FT(e.node, { opacity: 0, scale: 0.4 }, { opacity: 1, scale: 1, duration: 0.45, ease: "back.out(1.4)", immediateRender: false }, b);
      tl.set(e.node, { opacity: 0 }, 0);
      if (e.dateEl) UI.enter(tl, e.dateEl, b + 0.04, "rise", { d: 0.5, dy: 10 });
      e.lines.forEach((ln, j) => UI.enter(tl, ln.el, b + 0.08 + j * 0.05, "rise", { d: 0.5, dy: 10 }));
      tl.to(L.fill, { scaleX: (i + 0.5) / L.ev.length, duration: 0.6, ease: "power3.out" }, b - 0.12);
    });
    if (L.ev.length) tl.to(L.fill, { scaleX: 1, duration: 0.8, ease: "power2.inOut" }, L.ev[L.ev.length - 1].at + 0.5);
  });
  /* strike: red rule through each text line, node turns red, text steps back */
  if (strike) {
    const sAt = Math.min(t.exitAt - 0.6, Math.max(strike.e.at + 0.55, strike.L.ev[strike.L.ev.length - 1].at + 0.35));
    strike.e.lines.forEach((ln, j) => {
      const r = UI.el({ left: (strike.e.cx - ln.w / 2 - 6) + "px", top: (ln.y - 2) + "px", width: (ln.w + 12) + "px", height: "5px", borderRadius: "3px",
        background: "#E0242B", transformOrigin: "0 50%", boxShadow: "0 0 12px rgba(224,36,43,.5)" }, strike.e.g);
      FT(r, { scaleX: 0 }, { scaleX: 1, duration: 0.35, ease: "power2.inOut", immediateRender: false }, sAt + j * 0.12);
    });
    tl.to(strike.e.node, { background: T.red, borderColor: T.red, duration: 0.25 }, sAt);
    strike.at = sAt;
  }
  /* the active lane takes the light: others dim as it starts */
  const A = laneEls[active];
  if (A && laneEls.length > 1) {
    const dimAt = Math.max(A.start - 0.15, strike ? strike.at + 0.4 : 0);
    laneEls.forEach((L, li) => {
      if (li === active) return;
      const dimEls = [L.lab, L.track, L.fill, L.lit].concat(L.ev.filter((e) => !strike || e !== strike.e).map((e) => e.g));
      tl.to(dimEls, { opacity: 0.45, duration: 0.5, ease: "power2.out" }, Math.min(dimAt, t.exitAt - 0.5));
      tl.to(L.pnl, { background: "rgba(18,19,22,.6)", duration: 0.5, ease: "power2.out" }, Math.min(dimAt, t.exitAt - 0.5));
    });
    tl.to(A.pnl, { boxShadow: `0 24px 60px rgba(0,0,0,.5), 0 0 0 1px ${T.accent}44`, duration: 0.5, ease: "power2.out" }, Math.min(dimAt, t.exitAt - 0.5));
  }
  /* hold: a soft ring breathes on the last station of the active lane */
  if (A && A.ev.length) {
    const e = A.ev[A.ev.length - 1];
    const ring = UI.el({ left: (e.cx - 10) + "px", top: (A.nodeY - 10) + "px", width: "20px", height: "20px", borderRadius: "50%", border: `2px solid ${T.accent}`, boxSizing: "border-box", opacity: 0 }, A.pnl);
    for (let x = e.at + 0.5; x < t.exitAt - 0.6; x += 1.1) tl.fromTo(ring, { opacity: 0.8, scale: 1 }, { opacity: 0, scale: 2.4, duration: 1.0, ease: "power2.out", immediateRender: false }, x);
  }
  /* exit */
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
