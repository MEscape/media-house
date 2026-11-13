/* clean_panel: the everyday callout, lower third, key sentence or deadline chip as a precise
   panel: hairline border, a single accent bar, headline in the information face, extra lines
   below. Expo-out slide, fade exit. Style feel: clean. */
SKINS.clean_panel = (P, K, tl) => {
  const C = P.colors, c = P.content, T = K.timing(0.35), S = T.imp;
  const lines = [c.headline, ...c.body].map((s) => (s || "").trim()).filter(Boolean);
  const main = lines.shift() || "", extra = lines, eyebrow = (c.eyebrow || "").trim();
  const W = main.length > 26 ? 820 : 680, fs = main.length > 34 ? 46 : main.length > 18 ? 56 : 68;
  const rows = Math.max(1, Math.ceil(main.length * fs * 0.52 / (W - 96)));
  const H = 56 + rows * fs * 1.15 + extra.length * 44 + (eyebrow ? 40 : 0);
  const fit = K.fit(W, H, "center"), G = fit.g;
  const card = K.div({ left: "0px", top: "0px", width: W + "px", height: H + "px", boxSizing: "border-box", borderRadius: "14px",
    background: "rgba(14,14,16,.9)", border: "1px solid rgba(255,255,255,.16)", boxShadow: "0 20px 48px rgba(0,0,0,.36)" }, G);
  K.div({ left: "0px", top: "14px", width: "5px", height: (H - 28) + "px", background: C.yellow, borderRadius: "0 3px 3px 0" }, card);
  let y = 26;
  if (eyebrow) {
    const e = K.div({ left: "36px", top: y + "px", fontFamily: K.font("text"), fontSize: "22px", letterSpacing: "0.18em", color: C.yellow,
      textTransform: "uppercase", whiteSpace: "nowrap" }, card);
    e.textContent = eyebrow; y += 40;
  }
  const m = K.div({ left: "36px", top: y + "px", width: (W - 72) + "px", fontFamily: K.font("text"), fontWeight: "700", fontSize: fs + "px",
    lineHeight: Math.round(fs * 1.15) + "px", color: "#fff" }, card);
  m.textContent = main; y += rows * fs * 1.15;
  extra.forEach((t) => {
    const e = K.div({ left: "36px", top: (y + 6) + "px", width: (W - 72) + "px", fontFamily: K.font("text"), fontSize: "30px", color: "rgba(255,255,255,.78)" }, card);
    e.textContent = t; y += 44;
  });
  tl.set(card, { opacity: 0, x: -36 }, 0);
  tl.to(card, { opacity: 1, x: 0, duration: S + 0.25, ease: "expo.out" }, 0);
  tl.to(card, { opacity: 0, x: 18, duration: T.ex, ease: "power2.in" }, T.exitAt);
};
