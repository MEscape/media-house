/* price_swing: a price tag dropped on a string; damped pendulum swing, rolling price, yank exit. */
SKINS.price_swing = (P, K, tl) => {
  const C = P.colors, c = P.content, R = K.rng(P.seed), T = K.timing(0.45), S = T.imp;
  const price = c.price || c.headline, label = c.headline && c.price ? c.headline : "";
  const fit = K.fit(760, 760, "center"), G = fit.g;
  const swing = K.div({ left: "380px", top: "0px", width: "0px", height: "0px" }, G);       // pivot = top centre
  const string = K.div({ left: "-4px", top: "0px", width: "8px", height: "210px", background: C.white, boxShadow: "0 0 0 4px " + C.black }, swing);
  const tag = K.div({ left: "-300px", top: "190px", width: "600px", height: "380px" }, swing);
  const plate = K.plate(tag, 600, 380, C.yellow, R, { r: 26, wob: 6 });
  K.div({ left: "280px", top: "14px", width: "40px", height: "40px", borderRadius: "50%", background: C.black, boxShadow: "inset 0 0 0 7px " + C.white }, tag);
  const ey = c.eyebrow ? K.div({ left: "0px", top: "70px", width: "600px", textAlign: "center", fontFamily: K.font("body"), fontSize: "40px", letterSpacing: "8px", color: C.black }, tag) : null;
  if (ey) ey.textContent = c.eyebrow;
  const pv = K.div({ left: "0px", top: c.eyebrow ? "120px" : "92px", width: "600px", textAlign: "center", fontFamily: K.font("heavy"), fontSize: "190px", lineHeight: "200px",
    color: C.black, whiteSpace: "nowrap" }, tag);
  let chip = null;
  if (label) {
    chip = K.div({ left: "60px", top: "610px", width: "640px", height: "80px", background: C.black, border: "6px solid " + C.white, borderRadius: "14px",
      display: "flex", alignItems: "center", justifyContent: "center", fontFamily: K.font("body"), fontSize: "40px", letterSpacing: "3px", color: C.white, textTransform: "uppercase" }, G);
    chip.textContent = label;
  }
  tl.set(swing, { y: -820, rotation: 0, transformOrigin: "0px 0px" }, 0);
  tl.to(swing, { y: 0, duration: S + 0.12, ease: "power3.in" }, 0);
  const swings = [[20, 0.34], [-14, 0.3], [9.5, 0.27], [-6, 0.25], [3.8, 0.23], [-2.2, 0.22], [1.2, 0.2], [0, 0.2]];
  let t = S;
  swings.forEach(([deg, dur]) => { tl.to(swing, { rotation: deg, duration: dur, ease: "sine.inOut" }, t); t += dur; });
  K.alive(tl, swing, { rotation: 0.9 }, Math.max(t, S + 1.2), T.exitAt, 0.9);
  K.shake(tl, G, S, 5, 3, 0.04);
  if (chip) {
    tl.set(chip, { scale: 0, rotation: -8, opacity: 0, transformOrigin: "50% 50%" }, 0);
    tl.to(chip, { scale: 1, rotation: -2, opacity: 1, duration: 0.3, ease: "back.out(2.4)" }, S + 0.35);
  }
  K.count(tl, pv, price, S + 0.05, 0.7);
  tl.to(pv, { scale: 1.14, duration: 0.12, yoyo: true, repeat: 1, ease: "power2.out", transformOrigin: "50% 60%" }, S + 0.75);
  K.boil(tl, [{ el: plate.all[0], variants: plate.variants }, { el: plate.all[1], variants: plate.variants }, { el: plate.all[2], variants: plate.variants }, { el: plate.fill, variants: plate.variants }], S + 0.6, T.exitAt, 0.14);
  tl.to(swing, { y: 24, duration: 0.1, ease: "power2.out" }, T.exitAt);                                  // anticipation: dip, then yank
  tl.to(swing, { y: -900, rotation: -9, duration: T.ex - 0.1, ease: "power3.in" }, T.exitAt + 0.1);
  if (chip) tl.to(chip, { scale: 0, rotation: 12, opacity: 0, duration: 0.2, ease: "back.in(2)" }, T.exitAt);
};
