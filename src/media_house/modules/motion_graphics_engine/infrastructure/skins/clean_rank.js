/* clean_rank: a section opener as a typographic card: the rank numeral large and light, label in
   small caps, a hairline that draws across. Slide-up mask reveal, expo-out, no burst, no outline.
   Style feel: clean. */
SKINS.clean_rank = (P, K, tl) => {
  const C = P.colors, c = P.content, T = K.timing(0.4), S = T.imp;
  const rank = String(c.rank || ""), label = (c.rank_label || "PLATZ"), title = (c.headline || c.eyebrow || "");
  const fit = K.fit(760, 280, "center"), G = fit.g;
  const card = K.div({ left: "0px", top: "0px", width: "760px", height: "280px", boxSizing: "border-box", borderRadius: "16px",
    background: "rgba(14,14,16,.88)", border: "1px solid rgba(255,255,255,.16)", boxShadow: "0 24px 56px rgba(0,0,0,.38)", overflow: "hidden" }, G);
  const lab = K.div({ left: "40px", top: "34px", fontFamily: K.font("text"), fontSize: "26px", letterSpacing: "0.2em", color: C.yellow,
    textTransform: "uppercase", whiteSpace: "nowrap" }, card);
  lab.textContent = label;
  const num = K.div({ left: "36px", top: "78px", fontFamily: K.font("text"), fontWeight: "700", fontSize: "150px", lineHeight: "160px", color: "#fff",
    fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap" }, card);
  num.textContent = rank;
  const ttl = K.div({ left: "320px", top: "184px", width: "400px", textAlign: "right", fontFamily: K.font("text"), fontSize: "34px",
    letterSpacing: "0.04em", color: "rgba(255,255,255,.86)", lineHeight: "40px" }, card);
  ttl.textContent = title;
  const line = K.div({ left: "40px", top: "252px", width: "680px", height: "2px", background: C.yellow, transformOrigin: "0 50%" }, card);
  tl.set(card, { opacity: 0, y: 30 }, 0);
  tl.to(card, { opacity: 1, y: 0, duration: S + 0.3, ease: "expo.out" }, 0);
  tl.fromTo(num, { y: 70, opacity: 0 }, { y: 0, opacity: 1, duration: 0.55, ease: "expo.out", immediateRender: false }, S * 0.5);
  tl.fromTo(line, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, S);
  tl.to(card, { opacity: 0, y: -14, duration: T.ex, ease: "power2.in" }, T.exitAt);
};
