/* sc_stamp_slam: a rule stated once, stamped huge over the speaker. Spec: {text, sub?, tone?, beats?}
   tone: "good" (green), "bad" (red, default) or "neutral" (yellow).  The stamp slams in from 4x with a
   tilt, the layer shakes, it sways while it stays and flies off enlarged.  A transparent overlay: the
   speaker stays visible and the captions stay on. */
SKINS.sc_stamp_slam = (P, K, tl) => {
  const C = P.colors, S = (P.content && P.content.scene) || {}, T = K.timing(0.4), W = P.w, H = P.h;
  const tone = String(S.tone || "bad"), col = tone === "good" ? "#1faa59" : tone === "neutral" ? C.yellow : C.red;
  const text = String(S.text == null ? "" : S.text).toUpperCase(), sub = S.sub ? String(S.sub).toUpperCase() : "";
  const size = SH.fit(text, W * 0.74, 150, 60, "heavy");
  const bw = Math.min(W * 0.92, text.length * size * 0.56 + 120), bh = size + 90 + (sub ? 70 : 0);
  const s = SH.box(W / 2, H * 0.52, bw, bh, SH.txt(size, col, { paddingTop: "34px", boxSizing: "border-box", border: "14px solid " + col,
    borderRadius: "34px", background: "rgba(255,255,255,.93)" }, "heavy"));
  s.textContent = text;
  if (sub) { const e = K.div(SH.txt(46, "#14141c", { left: "0px", top: (size + 52) + "px", width: "100%" }), s); e.textContent = sub; }
  const at = Math.max(0, T.imp - 0.3), rot = -8;
  SH.pop(tl, s, { scale: 4, rotation: -30, autoAlpha: 0 }, { scale: 1, rotation: rot, autoAlpha: 1, duration: 0.3, ease: "power4.out" }, at);
  SH.shake(tl, at + 0.24, 14, 0.2);
  tl.to(s, { rotation: rot + 2, scale: 1.04, duration: 0.5, ease: "sine.inOut", yoyo: true, repeat: 1 }, at + 0.5);
  tl.to(s, { autoAlpha: 0, scale: 1.4, y: "-=80", duration: T.ex, ease: "power2.in" }, T.exitAt);
};
