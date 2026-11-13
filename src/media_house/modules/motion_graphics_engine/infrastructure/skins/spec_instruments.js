/* spec_instruments: product data as instruments: label, rolling number, ink underline that draws. */
SKINS.spec_instruments = (P, K, tl) => {
  const C = P.colors, c = P.content, R = K.rng(P.seed), T = K.timing(0.45), S = T.imp;
  const rows = c.specs.slice(0, 5), n = rows.length || 1, W = 700, H = 120 + n * 118 + (c.headline ? 80 : 0);
  const fit = K.fit(W + 80, H + 80, "center"), G = fit.g;
  const panel = K.div({ left: "40px", top: "40px", width: W + "px", height: H + "px" }, G);
  const plate = K.plate(panel, W, H, C.black, R, { r: 16, wob: 5, edge: 10, line: 6 });
  const tilt = (R() < 0.5 ? -1 : 1) * (0.8 + R() * 1.4);
  const dots = K.halftone(panel, W - 140, 100, 380, C.red, 26); dots.style.opacity = 0;
  let head = null, y = 26;
  if (c.headline) {
    head = K.div({ left: "34px", top: "20px", width: (W - 68) + "px", fontFamily: K.font("display"), fontSize: "64px", letterSpacing: "3px", color: C.yellow, textTransform: "uppercase", whiteSpace: "nowrap" }, panel);
    head.textContent = c.headline; y = 98;
  }
  const parts = rows.map(([label, value], i) => {
    const row = K.div({ left: "34px", top: (y + i * 118) + "px", width: (W - 68) + "px", height: "104px" }, panel);
    const lb = K.div({ left: "0px", top: "4px", fontFamily: K.font("body"), fontSize: "30px", letterSpacing: "5px", color: C.yellow, textTransform: "uppercase", whiteSpace: "nowrap" }, row);
    lb.textContent = label;
    const v = K.div({ right: "0px", left: "auto", top: "0px", textAlign: "right", fontFamily: K.font("heavy"), fontSize: "84px", lineHeight: "90px", color: C.white, whiteSpace: "nowrap" }, row);
    v.style.left = "auto"; v.style.right = "0px";
    const ul = K.div({ left: "0px", top: "94px", width: (W - 68) + "px", height: "8px", background: C.yellow, borderRadius: "4px", transformOrigin: "0 50%", boxShadow: "0 0 16px 2px " + C.yellow + "88" }, row);
    return { row, lb, v, ul, value, i };
  });
  tl.set(panel, { x: -420, rotation: tilt - 8, opacity: 0, transformOrigin: "50% 50%" }, 0);
  tl.to(panel, { x: 0, rotation: tilt, opacity: 1, duration: 0.42, ease: "back.out(1.5)" }, Math.max(0, S - 0.2));
  tl.set(dots, { opacity: 0 }, 0); tl.to(dots, { opacity: 0.35, duration: 0.5 }, S);
  if (head) { tl.set(head, { x: -40, opacity: 0 }, 0); tl.to(head, { x: 0, opacity: 1, duration: 0.25, ease: "power3.out" }, S + 0.1); }
  parts.forEach((p) => {
    const t = S + 0.2 + p.i * 0.12 + (p.i % 2) * 0.03;
    tl.set(p.row, { x: 120, opacity: 0 }, 0); tl.set(p.ul, { scaleX: 0 }, 0);
    tl.to(p.row, { x: 0, opacity: 1, duration: 0.28, ease: "back.out(1.8)" }, t);
    tl.to(p.ul, { scaleX: 1, duration: 0.45, ease: "power3.out" }, t + 0.12);
    K.count(tl, p.v, p.value, t + 0.05, 0.75);
    K.alive(tl, p.ul, { opacity: 0.5 }, t + 0.7, T.exitAt, 0.7);
    tl.to(p.row, { x: -160, opacity: 0, duration: T.ex * 0.7, ease: "power2.in" }, T.exitAt + p.i * 0.04);
  });
  K.alive(tl, panel, { rotation: tilt + (tilt > 0 ? -0.9 : 0.9), y: -3 }, S + 0.6, T.exitAt, 1.0);
  K.boil(tl, plate.all.map((el) => ({ el, variants: plate.variants })), S + 0.6, T.exitAt, 0.14);
  tl.to(panel, { x: 520, rotation: tilt + 10, opacity: 0, duration: T.ex, ease: "power3.in" }, T.exitAt);
};
