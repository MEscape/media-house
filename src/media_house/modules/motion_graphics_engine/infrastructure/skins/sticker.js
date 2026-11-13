/* sticker: the everyday callout / lower third / key sentence / deadline chip as a slapped-on
   sticker: white sticker edge, black outline, boiling hand-made edge, eyebrow tab, words that pop in
   one after another, sway while it stays, and a peel-off or drop exit (chosen by the seed so
   consecutive stickers do not leave the same way). */
SKINS.sticker = (P, K, tl) => {
  const C = P.colors, c = P.content, R = K.rng(P.seed), T = K.timing(0.4), S = T.imp;
  const lines = [c.headline, ...c.body].map((s) => (s || "").trim()).filter(Boolean);
  const main = lines.shift() || "", extra = lines;
  const hasEy = !!c.eyebrow, W = main.length > 26 ? 860 : 720;
  const fs = main.length > 34 ? 56 : main.length > 18 ? 68 : 84;
  const mainLines = Math.max(1, Math.ceil(main.length * fs * 0.5 / (W - 70)));
  const H = 44 + mainLines * fs * 1.1 + extra.length * 52 + (hasEy ? 34 : 0) + 24;
  const fit = K.fit(W + 80, H + 90, "center"), G = fit.g;
  const card = K.div({ left: "40px", top: "52px", width: W + "px", height: H + "px" }, G);
  const plate = K.plate(card, W, H, C.yellow, R, { r: 20, wob: 6 });
  const tilt = (R() < 0.5 ? -1 : 1) * (1.4 + R() * 2.2);
  const inner = K.div({ left: "36px", top: (hasEy ? 40 : 20) + "px", width: (W - 72) + "px" }, card);
  // eyebrow tab
  let tab = null;
  if (hasEy) {
    tab = K.div({ left: "26px", top: "-18px", padding: "4px 20px 2px", background: C.red, border: "5px solid " + C.black, borderRadius: "8px", transformOrigin: "0 100%" }, card);
    const t = K.div({ position: "relative", fontFamily: K.font("body"), fontSize: "28px", letterSpacing: "4px", color: C.white, textTransform: "uppercase", whiteSpace: "nowrap" }, tab);
    t.textContent = c.eyebrow;
  }
  // main text: words, highlighted ones in red
  const hl = new Set((c.highlight || []).map((w) => w.toLowerCase()));
  const words = [];
  const mainEl = K.div({ position: "relative", fontFamily: K.font("heavy"), fontSize: fs + "px", lineHeight: (fs * 1.1) + "px", color: C.black, textTransform: "uppercase",
    letterSpacing: "1px", width: (W - 72) + "px" }, inner);
  main.split(/\s+/).forEach((w, i, arr) => {
    const s = document.createElement("span");
    s.style.display = "inline-block"; s.style.transformOrigin = "50% 70%";
    s.style.color = hl.has(w.toLowerCase().replace(/[.,:;!?]/g, "")) ? C.red : C.black;
    s.textContent = w + (i < arr.length - 1 ? " " : ""); mainEl.appendChild(s); words.push(s);
  });
  const extraEls = extra.map((t) => {
    const e = K.div({ position: "relative", fontFamily: K.font("text"), fontSize: "40px", lineHeight: "50px", color: C.black, marginTop: "6px" }, inner);
    e.textContent = t; return e;
  });
  // timeline
  tl.set(card, { scale: 1.9, rotation: tilt - 9, opacity: 0, transformOrigin: "50% 50%" }, 0);
  const a0 = Math.min(0.16, S);
  tl.to(card, { scale: 0.93, scaleY: 0.82, rotation: tilt, opacity: 1, duration: a0, ease: "power4.in" }, S - a0);
  tl.to(card, { scaleX: 1, scaleY: 1, duration: 0.4, ease: "elastic.out(1, 0.38)" }, S);
  K.shake(tl, G, S, 6, 3, 0.04);
  if (tab) {
    tl.set(tab, { x: -60, rotation: -12, opacity: 0 }, 0);
    tl.to(tab, { x: 0, rotation: -3, opacity: 1, duration: 0.25, ease: "back.out(2.4)" }, S + 0.06);
  }
  words.forEach((w, i) => {
    const t = S + 0.1 + i * 0.07 + (i % 2) * 0.02;
    tl.set(w, { y: 26, opacity: 0, scale: 0.7 }, 0);
    tl.to(w, { y: 0, opacity: 1, scale: 1, duration: 0.22, ease: "back.out(2.2)" }, t);
    if (w.style.color === C.red.toLowerCase() || w.style.color.startsWith("rgb(196")) tl.to(w, { scale: 1.12, duration: 0.14, yoyo: true, repeat: 1, ease: "sine.inOut" }, t + 0.3);
  });
  extraEls.forEach((e, i) => {
    tl.set(e, { x: -30, opacity: 0 }, 0);
    tl.to(e, { x: 0, opacity: 1, duration: 0.25, ease: "power3.out" }, S + 0.25 + words.length * 0.07 + i * 0.1);
  });
  // alive: sway + boiling edge
  K.alive(tl, card, { rotation: tilt + (tilt > 0 ? -2.4 : 2.4), y: -8, scale: 1.018 }, S + 0.5, T.exitAt, 0.75);
  words.forEach((w, i) => K.alive(tl, w, { y: -3 - (i % 3) }, S + 0.7 + i * 0.05, T.exitAt, 0.5 + (i % 3) * 0.1));
  K.boil(tl, [{ el: plate.all[0], variants: plate.variants }, { el: plate.all[1], variants: plate.variants },
    { el: plate.all[2], variants: plate.variants }, { el: plate.fill, variants: plate.variants }], S + 0.5, T.exitAt, 0.14);
  // exit: peel or drop
  if (P.seed % 2) {
    tl.to(card, { rotation: tilt + 24, x: -900, scaleX: 1.5, scaleY: 0.8, duration: T.ex, ease: "power3.in" }, T.exitAt);
  } else {
    tl.to(card, { y: 420, rotation: tilt - 28, opacity: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
  }
};
