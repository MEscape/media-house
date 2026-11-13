/* timeline_ribbon: dated moments on a rail that draws itself; each dot pops when the rail reaches
   it, dates rise with a marker stroke, the newest dot keeps pulsing. Two lanes when rows carry one. */
SKINS.timeline_ribbon = (P, K, tl) => {
  const C = P.colors, c = P.content, R = K.rng(P.seed), T = K.timing(0.45), S = T.imp;
  const rows = c.rows.length ? c.rows : c.data.map((d) => [d[0]]);
  const ev = rows.map((r) => r.length >= 3 ? { lane: r[0], date: r[1], text: r.slice(2).join(" ") } : { lane: "", date: r[0], text: r.slice(1).join(" ") });
  const lanes = [...new Set(ev.map((e) => e.lane))], LH = 230, H = 90 + lanes.length * LH, W = 1560;
  const fit = K.fit(W + 80, H + 40, "center"), G = fit.g;
  const panel = K.div({ left: "40px", top: "20px", width: W + "px", height: H + "px" }, G);
  const plate = K.plate(panel, W, H, C.black, R, { r: 24, wob: 6, edge: 10, line: 7 });
  const sw = K.div({ left: "0px", top: "0px", width: W + "px", height: H + "px" }, panel);
  tl.set(panel, { y: 90, opacity: 0, scale: 0.92, transformOrigin: "50% 50%" }, 0);
  tl.to(panel, { y: 0, opacity: 1, scale: 1, duration: 0.4, ease: "back.out(1.6)" }, Math.max(0, S - 0.25));
  lanes.forEach((lane, li) => {
    const mine = ev.filter((e) => e.lane === lane), top = 40 + li * LH, railY = top + 100, x0 = 130, x1 = W - 130;
    if (lane) { const lb = K.div({ left: "36px", top: (top - 6) + "px", fontFamily: K.font("body"), fontSize: "26px", letterSpacing: "5px", color: C.yellow, textTransform: "uppercase" }, sw); lb.textContent = lane; }
    const rail = K.div({ left: x0 + "px", top: (railY - 6) + "px", width: (x1 - x0) + "px", height: "12px", background: C.white, borderRadius: "6px", transformOrigin: "0 50%", boxShadow: "0 0 0 4px " + C.black }, sw);
    tl.set(rail, { scaleX: 0 }, 0);
    const t0 = S + 0.1 + li * 0.25, rdur = 0.9;
    tl.to(rail, { scaleX: 1, duration: rdur, ease: "power2.inOut" }, t0);
    mine.forEach((e, i) => {
      const f = mine.length > 1 ? i / (mine.length - 1) : 0.5, x = x0 + f * (x1 - x0), t = t0 + f * rdur * 0.9;
      const dot = K.div({ left: (x - 22) + "px", top: (railY - 22) + "px", width: "44px", height: "44px", borderRadius: "50%", background: C.yellow, border: "7px solid " + C.black, boxShadow: "0 0 0 5px #fff" }, sw);
      const date = K.div({ left: (x - 170) + "px", top: (railY - 110) + "px", width: "340px", textAlign: "center", fontFamily: K.font("heavy"), fontSize: "72px", lineHeight: "76px", color: C.yellow,
        webkitTextStroke: "9px " + C.black, paintOrder: "stroke fill", whiteSpace: "nowrap" }, sw);
      date.textContent = e.date;
      const txt = K.div({ left: (x - 190) + "px", top: (railY + 36) + "px", width: "380px", textAlign: "center", fontFamily: K.font("text"), fontSize: "36px", lineHeight: "42px", color: C.white }, sw);
      txt.textContent = e.text;
      const mk = K.marker(sw, x - 100, railY - 30, 200, 16, C.red, R);
      tl.set([dot, date, txt, mk], { opacity: 0 }, 0); tl.set(dot, { scale: 0 }, 0); tl.set(mk, { scaleX: 0 }, 0);
      tl.to(dot, { scale: 1, opacity: 1, duration: 0.3, ease: "back.out(3)" }, t);
      tl.fromTo(date, { y: 40, opacity: 0, scale: 0.7 }, { y: 0, opacity: 1, scale: 1, duration: 0.3, ease: "back.out(2.2)", immediateRender: false }, t + 0.05);
      tl.to(mk, { scaleX: 1, opacity: 0.95, duration: 0.3, ease: "power3.out" }, t + 0.25);
      tl.fromTo(txt, { y: 18, opacity: 0 }, { y: 0, opacity: 1, duration: 0.3, ease: "power2.out", immediateRender: false }, t + 0.18);
      if (i === mine.length - 1) K.alive(tl, dot, { scale: 1.35 }, t + 0.5, T.exitAt, 0.55);
      tl.to([date, txt, mk], { y: 50, opacity: 0, duration: T.ex * 0.7, ease: "power2.in" }, T.exitAt + f * 0.1);
      tl.to(dot, { scale: 0, duration: T.ex * 0.6, ease: "back.in(2.5)" }, T.exitAt + f * 0.1);
    });
    tl.to(rail, { scaleX: 0, transformOrigin: "100% 50%", duration: T.ex, ease: "power3.in" }, T.exitAt);
  });
  K.boil(tl, plate.all.map((el) => ({ el, variants: plate.variants })), S + 0.4, T.exitAt, 0.14);
  tl.to(panel, { y: 70, opacity: 0, duration: T.ex, ease: "power2.in" }, T.exitAt + 0.05);
};
