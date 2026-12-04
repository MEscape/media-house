/* sc_ribbon_minis: a ribbon with a name, and a row of mini product cards peeking in at the bottom. Spec: {text?, items:[{n?}], beats?}
   (pictures: one per item).  The ribbon slides in top left, the cards fly up numbered, bob, and drop
   away.  Transparent overlay over the speaker (a lineup: "drei Artikel"). */
SKINS.sc_ribbon_minis = (P, K, tl) => {
  const C = P.colors, S = (P.content && P.content.scene) || {}, T = K.timing(0.4), W = P.w, H = P.h;
  const text = String(S.text == null ? "" : S.text).toUpperCase();
  if (text) {
    const rw = Math.min(W * 0.8, 120 + text.length * 56);
    const r = SH.chip(text, 20 + rw / 2, H * 0.1, rw, 150, C.red, "#fff", SH.fit(text, rw - 60, 98, 50, "body"), K.stage);
    SH.pop(tl, r, { x: -800, rotation: -12 }, { x: 0, rotation: -4, duration: 0.5, ease: "back.out(1.5)" }, 0.05);
    tl.to(r, { autoAlpha: 0, x: -500, duration: T.ex, ease: "power2.in" }, T.exitAt);
  }
  const items = (S.items || []).slice(0, 4), n = Math.max(items.length, P.images.length);
  const t = SH.beats(n, 0.3, Math.max(0.6, T.exitAt - 0.8));
  for (let i = 0; i < n; i++) {
    const sp = 280, x = W / 2 - ((n - 1) * sp) / 2 + i * sp, y = H * 0.815;
    const d = SH.box(x, y, 250, 250, { background: "rgba(255,255,255,.94)", borderRadius: "36px", boxShadow: "0 22px 40px rgba(0,0,0,.4)" });
    if (P.images[i]) SH.pic(P.images[i], { left: "6%", top: "6%", width: "88%", height: "88%" }, d);
    const nb = SH.box(50, 44, 70, 70, SH.txt(46, "#fff", { background: "#14141c", borderRadius: "50%", paddingTop: "10px", boxSizing: "border-box" }), d);
    nb.textContent = String((items[i] && items[i].n) || i + 1);
    SH.pop(tl, d, { y: 700, rotation: 20 * (i - 1), scale: 0.4 }, { y: 0, rotation: 4 * (i - 1), scale: 1, duration: 0.6, ease: "back.out(1.5)" }, t[i]);
    K.alive(tl, d, { y: -14 }, t[i] + 0.7, T.exitAt, 0.8);
    tl.to(d, { y: 700, rotation: 20 * (i - 1), autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt + i * 0.04);
  }
};
