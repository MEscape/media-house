/* sc_hero_lines: the product slams in huge, keyword lines land on the spoken words. Spec: {lines:[{text, color?}|text], beats?}
   (1 picture).  Three colour bars sweep in behind it, the product drops from 3x with a spin and floats,
   every line slams in at its beat with a shake.  Full-screen on the grid ground. */
SKINS.sc_hero_lines = (P, K, tl) => {
  const C = P.colors, S = (P.content && P.content.scene) || {}, T = K.timing(0.5), W = P.w, H = P.h;
  K.ground(tl, T.imp * 0.3, T);
  [C.black, C.red, C.yellow].forEach((c, i) => {
    const bar = K.div({ left: "-20%", top: (H * 0.2 + i * 150) + "px", width: "140%", height: "150px", background: c, transform: "rotate(-9deg)", opacity: 0.95 });
    SH.pop(tl, bar, { x: i % 2 ? 1500 : -1500 }, { x: 0, duration: 0.5, ease: "power4.out" }, 0.05 + i * 0.07);
    tl.to(bar, { x: i % 2 ? -1500 : 1500, duration: T.ex, ease: "power3.in" }, T.exitAt);
  });
  const h = SH.box(W / 2, H * 0.55, W * 0.92, W * 0.92);
  if (P.images.length) SH.pic(P.images[0], { left: "0px", top: "0px", width: "100%", height: "100%", filter: "drop-shadow(0 40px 36px rgba(0,0,0,.65))" }, h);
  SH.pop(tl, h, { scale: 3.2, rotation: -28, autoAlpha: 0, y: 500 }, { scale: 1, rotation: -5, autoAlpha: 1, y: 0, duration: 0.55, ease: "power4.out" }, 0.1);
  SH.shake(tl, 0.55, 20, 0.28);
  K.alive(tl, h, { y: -26, rotation: 3 }, 0.9, T.exitAt, 1.0);
  tl.to(h, { y: -900, rotation: 25, scale: 1.4, autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
  const lines = (S.lines || []).slice(0, 4).map((l) => (typeof l === "string" ? { text: l } : l));
  const t = SH.beats(lines.length, 0.5, Math.max(0.8, T.exitAt - 0.5));
  lines.forEach((l, i) => {
    const txt = String(l.text).toUpperCase(), sz = Math.min(150, SH.fit(txt, W * 0.94, 150, 60, "heavy"));
    const w = SH.box(W / 2, H * 0.13 + i * 150, W, 150, SH.txt(sz, l.color || (i % 2 ? C.yellow : "#fff"),
      Object.assign({ letterSpacing: "3px" }, SH.outline(Math.round(sz * 0.08))), "heavy"));
    w.textContent = txt;
    SH.pop(tl, w, { scale: 4, rotation: -10 + i * 8, autoAlpha: 0 }, { scale: 1, rotation: -3 + i * 3, autoAlpha: 1, duration: 0.3, ease: "power4.out" }, t[i]);
    SH.shake(tl, t[i] + 0.2, 10, 0.18);
    tl.to(w, { autoAlpha: 0, x: i % 2 ? 900 : -900, duration: T.ex, ease: "power2.in" }, T.exitAt);
  });
};
