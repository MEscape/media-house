/* rank_slam: "PLATZ N" on its own: comic burst with the rank numeral, ribbon label that slams
   across with squash and stretch, speed lines and sparks, boiling outline while it stays. */
SKINS.rank_slam = (P, K, tl) => {
  const C = P.colors, c = P.content, R = K.rng(P.seed), T = K.timing(0.45), S = T.imp;
  const rank = String(c.rank || ""), label = (c.rank_label || "PLATZ");
  const fit = K.fit(900, 760, "center"), G = fit.g, cx = 450, cy = 380;
  const lines = K.div({ left: (cx - 960) + "px", top: (cy - 540) + "px", width: "1920px", height: "1080px" }, G);
  const lsv = K.svg("svg", { width: 1920, height: 1080, viewBox: "-960 -540 1920 1080" }, lines);
  const le = [];
  for (let i = 0; i < 26; i++) {
    const a = R() * Math.PI * 2, r0 = 300 + R() * 60, r1 = r0 + 160 + R() * 380;
    le.push(K.svg("line", { x1: Math.cos(a) * r0, y1: Math.sin(a) * r0, x2: Math.cos(a) * r1, y2: Math.sin(a) * r1, stroke: i % 4 ? C.white : C.yellow, "stroke-width": 3 + R() * 8, "stroke-linecap": "round", opacity: 0 }, lsv));
  }
  const burst = K.div({ left: (cx - 400) + "px", top: (cy - 400) + "px", width: "800px", height: "800px" }, G);
  const bsv = K.svg("svg", { width: 800, height: 800, viewBox: "-400 -400 800 800" }, burst);
  const vars = [0, 1, 2].map((i) => { const rr = K.rng(P.seed * 17 + i * 313); return [K.burstPath(235, 370, 14, 0.18, rr), K.burstPath(195, 310, 14, 0.18, rr)]; });
  const sh = K.svg("path", { d: vars[0][0], fill: C.black, "fill-opacity": 0.45, transform: "translate(14 20)" }, bsv);
  const ou = K.svg("path", { d: vars[0][0], fill: C.black, stroke: C.black, "stroke-width": 24, "stroke-linejoin": "round" }, bsv);
  const rd = K.svg("path", { d: vars[0][0], fill: C.red }, bsv);
  const yl = K.svg("path", { d: vars[0][1], fill: C.yellow, stroke: C.black, "stroke-width": 8, "stroke-linejoin": "round" }, bsv);
  const num = K.div({ left: (cx - 250) + "px", top: (cy - 230) + "px", width: "500px", textAlign: "center", fontFamily: K.font("heavy"), fontSize: "420px", lineHeight: "460px", color: C.white,
    webkitTextStroke: "20px " + C.black, paintOrder: "stroke fill", textShadow: "0 16px 0 rgba(0,0,0,.45)" }, G);
  num.textContent = rank;
  const rib = K.div({ left: (cx - 360) + "px", top: (cy + 170) + "px", width: "720px", height: "150px", background: C.yellow, border: "10px solid " + C.black, borderRadius: "8px",
    boxShadow: "14px 16px 0 rgba(0,0,0,.45)", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: K.font("display"), fontSize: "140px", letterSpacing: "6px", color: C.black }, G);
  rib.textContent = label;
  tl.set(burst, { scale: 0, rotation: -14, transformOrigin: "50% 50%" }, 0);
  const a0 = Math.min(0.1, S);
  tl.to(burst, { scale: 0.7, duration: a0, ease: "power2.in" }, S - a0);
  tl.to(burst, { scale: 1.06, rotation: 2, duration: 0.2, ease: "power3.out" }, S);
  tl.to(burst, { scale: 0.95, duration: 0.45, ease: "elastic.out(1, 0.45)" }, S + 0.2);
  tl.set(num, { scale: 0.2, rotation: -16, opacity: 0, transformOrigin: "50% 55%" }, 0);
  tl.to(num, { scale: 1.18, rotation: 3, opacity: 1, duration: 0.22, ease: "power3.out" }, S + 0.05);
  tl.to(num, { scale: 1, rotation: 0, duration: 0.45, ease: "elastic.out(1, 0.4)" }, S + 0.27);
  tl.set(rib, { x: -1000, scaleX: 1.8, scaleY: 0.7, rotation: -5, opacity: 1, transformOrigin: "50% 50%" }, 0);
  tl.to(rib, { x: 0, scaleX: 1, scaleY: 1, rotation: -4, duration: 0.2, ease: "power4.out" }, S + 0.18);
  tl.to(rib, { scaleY: 0.82, scaleX: 1.08, duration: 0.06, yoyo: true, repeat: 1, ease: "power1.inOut" }, S + 0.38);
  K.shake(tl, G, S + 0.38, 9, 4, 0.045);
  le.forEach((l, i) => { const t = S + (i % 6) * 0.012;
    tl.fromTo(l, { opacity: 0, scale: 0.55, transformOrigin: "0px 0px" }, { opacity: 0.95, scale: 1, duration: 0.14, ease: "power3.out", immediateRender: false }, t);
    tl.to(l, { opacity: 0, duration: 0.25 }, t + 0.14 + (i % 5) * 0.03); });
  let k = 0;
  for (let t = S + 0.45; t < T.exitAt; t += 0.125, k++) {
    const v = vars[k % 3];
    tl.set([sh, ou, rd], { attr: { d: v[0] } }, t); tl.set(yl, { attr: { d: v[1] } }, t);
    tl.set(burst, { rotation: 1.4 * Math.sin(k * 1.7), scale: 0.95 + 0.01 * Math.sin(k * 2.3) }, t);
  }
  K.alive(tl, rib, { y: -6, rotation: -3 }, S + 0.8, T.exitAt, 0.8);
  K.alive(tl, num, { scale: 1.03 }, S + 0.8, T.exitAt, 0.7);
  K.sparks(tl, G, cx, cy, S + 0.38, 30, R, [C.yellow, C.fire]);
  tl.to(rib, { x: 1100, scaleX: 1.7, scaleY: 0.8, duration: T.ex * 0.7, ease: "power3.in" }, T.exitAt);
  tl.to(num, { y: -300, scale: 1.3, opacity: 0, duration: T.ex * 0.8, ease: "power3.in" }, T.exitAt);
  tl.to(burst, { scale: 0.05, rotation: 140, duration: T.ex * 0.85, ease: "back.in(2.2)" }, T.exitAt + T.ex * 0.15);
};
