/* clean_stat: one measure as a calm information card: small-caps label, a number that counts up
   (tabular figures) and lands, a hairline rule that draws to the end value. One accent colour,
   soft depth, expo-out entrance, no outline, no overshoot, no shake. Style feel: clean. */
SKINS.clean_stat = (P, K, tl) => {
  const C = P.colors, c = P.content, T = K.timing(0.4), S = T.imp;
  const d = c.data[0] || ["", 0, ""], label = d[0] || c.headline || c.eyebrow || "", unit = d[2] || "";
  const num = d[1], text = (Number.isInteger(num) ? String(num) : String(num).replace(".", ","));
  const fit = K.fit(640, 300, "center"), G = fit.g;
  const card = K.div({ left: "0px", top: "0px", width: "640px", height: "300px", boxSizing: "border-box", borderRadius: "16px",
    background: "rgba(14,14,16,.88)", border: "1px solid rgba(255,255,255,.16)", boxShadow: "0 24px 56px rgba(0,0,0,.38)" }, G);
  const lab = K.div({ left: "36px", top: "30px", width: "568px", fontFamily: K.font("text"), fontSize: "26px", letterSpacing: "0.16em",
    color: "rgba(255,255,255,.72)", textTransform: "uppercase", whiteSpace: "nowrap" }, card);
  lab.textContent = label;
  const val = K.div({ left: "36px", top: "74px", width: "568px", fontFamily: K.font("text"), fontWeight: "700", fontSize: (text.length > 6 ? 112 : 148) + "px",
    lineHeight: "170px", color: "#fff", whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums" }, card);
  const un = K.div({ left: "404px", width: "200px", textAlign: "right", top: "30px", fontFamily: K.font("text"), fontSize: "26px", letterSpacing: "0.12em", color: C.yellow,
    textTransform: "uppercase", whiteSpace: "nowrap" }, card);
  un.textContent = unit;
  const rule = K.div({ left: "36px", top: "262px", width: "568px", height: "2px", background: "rgba(255,255,255,.18)" }, card);
  const bar = K.div({ left: "0px", top: "0px", width: "568px", height: "2px", background: C.yellow, transformOrigin: "0 50%" }, rule);
  const dur = 0.9;
  tl.set(card, { opacity: 0, y: 28 }, 0);
  tl.to(card, { opacity: 1, y: 0, duration: S + 0.25, ease: "expo.out" }, 0);
  tl.fromTo(bar, { scaleX: 0 }, { scaleX: 1, duration: dur, ease: "expo.out", immediateRender: false }, S);
  K.count(tl, val, text, S, dur, "expo.out");
  tl.to(card, { opacity: 0, y: -12, duration: T.ex, ease: "power2.in" }, T.exitAt);
};
