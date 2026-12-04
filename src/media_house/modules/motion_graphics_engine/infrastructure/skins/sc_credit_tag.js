/* sc_credit_tag: the credit of a third-party clip. Spec: {text}  (no picture).  A small dark chip with a yellow edge slides in
   centred under the captions, stays while the clip plays and slides out.  A transparent overlay (full-screen clips included). */
SKINS.sc_credit_tag = (P, K, tl) => {
  const C = P.colors, S = (P.content && P.content.scene) || {}, T = K.timing(0.35), W = P.w, H = P.h;
  const text = String(S.text == null ? "" : S.text).toUpperCase();
  if (!text) return;
  const w = Math.min(W * 0.92, 90 + text.length * 30);
  const d = SH.chip(text, W / 2, H * 0.86, w, 84, "#14141c", "#fff", SH.fit(text, w - 50, 46, 28, "body"), K.stage);
  d.style.border = "4px solid " + C.yellow;
  SH.pop(tl, d, { y: 160, autoAlpha: 0 }, { y: 0, autoAlpha: 1, duration: 0.4, ease: "back.out(1.3)" }, 0.05);
  tl.to(d, { y: 160, autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
};
