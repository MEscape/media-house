/* strike_stamp: the old value is struck with a red slash that slams across it, the new one is
   stamped in. Old shakes and dims, new lands with a burst of sparks. */
SKINS.strike_stamp = (P, K, tl) => {
  const C = P.colors, c = P.content, R = K.rng(P.seed), T = K.timing(0.45), S = T.imp;
  const old = c.body[0] || "", now = c.headline || "";
  const fit = K.fit(900, 440, "center"), G = fit.g;
  const card = K.div({ left: "40px", top: "40px", width: "820px", height: "360px" }, G);
  const plate = K.plate(card, 820, 360, C.black, R, { r: 22, wob: 6, edge: 10 });
  let ey = null;
  if (c.eyebrow) { ey = K.div({ left: "34px", top: "22px", fontFamily: K.font("body"), fontSize: "32px", letterSpacing: "6px", color: C.yellow, textTransform: "uppercase" }, card); ey.textContent = c.eyebrow; }
  const o = K.div({ left: "34px", top: "70px", width: "752px", textAlign: "center", fontFamily: K.font("heavy"), fontSize: "150px", lineHeight: "160px", color: "#9aa0a6", whiteSpace: "nowrap" }, card);
  o.textContent = old;
  const slash = K.div({ left: "60px", top: "135px", width: "700px", height: "26px", background: C.red, borderRadius: "13px", boxShadow: "0 0 0 5px " + C.black, transformOrigin: "0 50%", rotate: "-4deg" }, card);
  const nw = K.div({ left: "34px", top: "230px", width: "752px", textAlign: "center", fontFamily: K.font("heavy"), fontSize: "110px", lineHeight: "116px", color: C.white, whiteSpace: "nowrap",
    webkitTextStroke: "10px " + C.black, paintOrder: "stroke fill" }, card);
  nw.textContent = now;
  tl.set(card, { y: 80, scale: 0.7, opacity: 0, transformOrigin: "50% 50%" }, 0);
  tl.to(card, { y: 0, scale: 1, opacity: 1, duration: 0.4, ease: "back.out(1.8)" }, Math.max(0, S - 0.25));
  if (ey) { tl.set(ey, { opacity: 0 }, 0); tl.to(ey, { opacity: 1, duration: 0.2 }, S); }
  tl.set(o, { scale: 1.3, opacity: 0, transformOrigin: "50% 50%" }, 0);
  tl.to(o, { scale: 1, opacity: 1, duration: 0.22, ease: "power3.out" }, S);
  tl.set(slash, { scaleX: 0 }, 0);
  const sa = S + 0.45;
  tl.to(slash, { scaleX: 1, duration: 0.14, ease: "power4.in" }, sa);
  tl.to(o, { x: -8, duration: 0.04 }, sa + 0.14); tl.to(o, { x: 8, duration: 0.04 }, sa + 0.18); tl.to(o, { x: 0, opacity: 0.55, duration: 0.12 }, sa + 0.22);
  K.shake(tl, G, sa + 0.14, 8, 3, 0.04);
  tl.set(nw, { scale: 2.6, rotation: 8, opacity: 0, transformOrigin: "50% 50%" }, 0);
  const ns = sa + 0.5;
  tl.to(nw, { scale: 0.92, rotation: -2, opacity: 1, duration: 0.16, ease: "power4.in" }, ns);
  tl.to(nw, { scale: 1, duration: 0.4, ease: "elastic.out(1, 0.45)" }, ns + 0.16);
  K.shake(tl, G, ns + 0.16, 10, 4, 0.04);
  K.sparks(tl, G, 450, 330, ns + 0.16, 26, R, [C.yellow, C.fire]);
  K.alive(tl, nw, { scale: 1.03 }, ns + 0.6, T.exitAt, 0.7);
  K.boil(tl, plate.all.map((el) => ({ el, variants: plate.variants })), S, T.exitAt, 0.14);
  tl.to(card, { y: 360, rotation: 14, opacity: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
};
