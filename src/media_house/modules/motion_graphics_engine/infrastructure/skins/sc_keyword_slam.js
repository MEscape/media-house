/* sc_keyword_slam: the keyword, huge, over the speaker (LAUT, FALSCH, DER LAUTESTE ...). Spec: {text, accent?, beats?}
   Every word slams in from 5x on its beat (the spoken word), the layer shakes, the block pulses and
   leaves sideways.  Outlined type in the heavy face, the accent word in yellow.  Transparent overlay. */
SKINS.sc_keyword_slam = (P, K, tl) => {
  const C = P.colors, S = (P.content && P.content.scene) || {}, T = K.timing(0.4), W = P.w, H = P.h;
  const words = String(S.text == null ? "" : S.text).toUpperCase().split(/\s+/).filter(Boolean).slice(0, 6);
  if (!words.length) return;
  const half = Math.ceil(words.length / 2);
  const lines = words.length > 2 ? [words.slice(0, half), words.slice(half)] : words.map((w) => [w]);
  const norm = (s) => String(s).toUpperCase().replace(/[^\p{L}\p{N}]+/gu, "");
  const acc = S.accent == null ? -1 : words.findIndex((w) => norm(w) === norm(S.accent));
  /* above the head (4-20 % of the height): the face and the captions stay free */
  const size = Math.min(Math.floor((H * 0.17) / (lines.length * 1.05)), ...lines.map((l) => SH.fit(l.join("  "), W * 0.84, 250, 70, "heavy")));
  const lh = Math.round(size * 1.05), top = H * 0.12 - (lines.length * lh) / 2;
  const t = SH.beats(words.length, Math.max(0.05, T.imp - 0.25), Math.max(T.imp, T.exitAt - 0.6));
  let n = 0;
  lines.forEach((ln, li) => {
    const row = SH.box(W / 2, top + li * lh + lh / 2, W, lh + 40, { display: "flex", justifyContent: "center", alignItems: "center", whiteSpace: "pre" });
    ln.forEach((w, wi) => {
      const e = document.createElement("span");
      Object.assign(e.style, SH.txt(size, n === acc ? C.yellow : "#fff", Object.assign({ letterSpacing: "3px", display: "inline-block", margin: "0 " + Math.round(size * 0.12) + "px" }, SH.outline(Math.round(size * 0.06))), "heavy"));
      e.textContent = w;
      row.appendChild(e);
      const k = n++, at = t[Math.min(k, t.length - 1)];
      SH.pop(tl, e, { scale: 5, rotation: -10 + k * 6, autoAlpha: 0 }, { scale: 1, rotation: -3 + k * 2, autoAlpha: 1, duration: 0.28, ease: "power4.out" }, at);
      SH.shake(tl, at + 0.2, 12 + 2 * k, 0.2);
      tl.to(e, { scale: 1.05, duration: 0.4, ease: "sine.inOut", yoyo: true, repeat: 1 }, at + 0.5);
      tl.to(e, { autoAlpha: 0, x: (k % 2 ? 900 : -900), duration: T.ex, ease: "power2.in" }, T.exitAt);
    });
  });
};
