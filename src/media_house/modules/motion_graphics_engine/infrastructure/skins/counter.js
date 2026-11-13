/* counter: one measure as an event: ring that fills, tick marks that light up with the count,
   a number that rolls up and lands with a pulse, spark burst on arrival. */
SKINS.counter = (P, K, tl) => {
  const C = P.colors, c = P.content, R = K.rng(P.seed), T = K.timing(0.45), S = T.imp;
  const d = c.data[0] || ["", 0, ""], label = d[0] || c.headline || c.eyebrow, unit = d[2] || "";
  const num = d[1], text = (Number.isInteger(num) ? String(num) : String(num).replace(".", ","));
  const fit = K.fit(640, 700, "center"), G = fit.g, cx = 320, cy = 400, r = 230;
  const grp = K.div({ left: "0px", top: "0px", width: "640px", height: "700px" }, G);
  const sv = K.svg("svg", { width: 640, height: 700, viewBox: "0 0 640 700" }, grp);
  const circ = 2 * Math.PI * r;
  K.svg("circle", { cx, cy, r, fill: C.black, "fill-opacity": 0.55, stroke: C.black, "stroke-width": 44 }, sv);
  K.svg("circle", { cx, cy, r, fill: "none", stroke: "#fff", "stroke-opacity": 0.18, "stroke-width": 26 }, sv);
  const arc = K.svg("circle", { cx, cy, r, fill: "none", stroke: C.yellow, "stroke-width": 26, "stroke-linecap": "round",
    "stroke-dasharray": circ, "stroke-dashoffset": circ, transform: `rotate(-90 ${cx} ${cy})` }, sv);
  const ticks = [];
  for (let i = 0; i < 36; i++) {
    const a = (i / 36) * Math.PI * 2 - Math.PI / 2, r0 = r + 34, r1 = r + (i % 3 ? 48 : 66);
    ticks.push(K.svg("line", { x1: cx + Math.cos(a) * r0, y1: cy + Math.sin(a) * r0, x2: cx + Math.cos(a) * r1, y2: cy + Math.sin(a) * r1,
      stroke: C.white, "stroke-width": 7, "stroke-linecap": "round", opacity: 0.25 }, sv));
  }
  const val = K.div({ left: "60px", top: (cy - 150) + "px", width: "520px", textAlign: "center", fontFamily: K.font("heavy"), fontSize: (text.length > 5 ? 150 : 210) + "px",
    lineHeight: "230px", color: C.white, whiteSpace: "nowrap", webkitTextStroke: "12px " + C.black, paintOrder: "stroke fill", textShadow: "0 10px 0 rgba(0,0,0,.5)" }, grp);
  const un = K.div({ left: "60px", top: (cy + 70) + "px", width: "520px", textAlign: "center", fontFamily: K.font("body"), fontSize: (unit.length > 8 ? 46 : 58) + "px", letterSpacing: "5px",
    color: C.yellow, textTransform: "uppercase", whiteSpace: "nowrap", webkitTextStroke: "9px " + C.black, paintOrder: "stroke fill" }, grp);
  un.textContent = unit;
  let lab = null;
  if (label) {
    lab = K.div({ left: "70px", top: "20px", width: "500px", height: "90px", background: C.red, border: "7px solid " + C.black, borderRadius: "10px", boxShadow: "0 0 0 6px #fff, 12px 14px 0 rgba(0,0,0,.45)",
      display: "flex", alignItems: "center", justifyContent: "center", fontFamily: K.font("display"), fontSize: "58px", letterSpacing: "3px", color: C.white, textTransform: "uppercase", whiteSpace: "nowrap" }, grp);
    lab.textContent = label;
  }
  const dur = 1.0;
  tl.set(grp, { scale: 0.3, rotation: -14, opacity: 0, transformOrigin: "50% 57%" }, 0);
  tl.to(grp, { scale: 1.08, rotation: 2, opacity: 1, duration: S + 0.16, ease: "power3.out" }, 0);
  tl.to(grp, { scale: 1, rotation: 0, duration: 0.4, ease: "elastic.out(1, 0.45)" }, S + 0.16);
  tl.fromTo(arc, { attr: { "stroke-dashoffset": circ } }, { attr: { "stroke-dashoffset": 0 }, duration: dur, ease: "power2.out", immediateRender: false }, S);
  ticks.forEach((tk, i) => tl.to(tk, { opacity: 1, duration: 0.08 }, S + (i / 36) * dur * 0.85));
  const hold = { v: text };
  const n = K.parseNumber(text);
  K.count(tl, val, text, S, dur);
  if (lab) { tl.set(lab, { y: -40, rotation: 6, opacity: 0 }, 0); tl.to(lab, { y: 0, rotation: -2, opacity: 1, duration: 0.3, ease: "back.out(2.2)" }, S + 0.05); }
  tl.to(val, { scale: 1.16, duration: 0.12, ease: "power2.out", transformOrigin: "50% 55%" }, S + dur);
  tl.to(val, { scale: 1, duration: 0.35, ease: "elastic.out(1, 0.5)" }, S + dur + 0.12);
  K.shake(tl, G, S + dur, 6, 3, 0.04);
  K.sparks(tl, G, cx, cy - r, S + dur, 22, R, [C.yellow, C.fire], { v: 260, vr: 360, life: 0.5, lr: 0.5, a0: -0.1, a1: -0.9 });
  K.alive(tl, arc, { opacity: 0.7 }, S + dur + 0.4, T.exitAt, 0.6);
  K.alive(tl, grp, { rotation: 1.2 }, S + dur + 0.5, T.exitAt, 1.0);
  tl.to(grp, { scale: 0.05, rotation: 120, opacity: 0, duration: T.ex, ease: "back.in(2)" }, T.exitAt);
};
