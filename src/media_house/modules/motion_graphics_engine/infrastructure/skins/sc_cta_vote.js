/* sc_cta_vote: the closing question with the products to choose from. Spec: {lines:[...], hot?, items:[{name}], chip?}
   (pictures: one per item).  The question lines slam up one by one (the hot line in yellow), the product
   cards fly in numbered and bob, a chip pops under them ("Schreib es in die Kommentare").  Full-screen. */
SKINS.sc_cta_vote = (P, K, tl) => {
  const C = P.colors, S = (P.content && P.content.scene) || {}, T = K.timing(0.45), W = P.w, H = P.h;
  K.ground(tl, T.imp * 0.3, T);
  const lines = (S.lines || [S.text || ""]).map(String).slice(0, 4);
  const hot = S.hot == null ? lines.length - 1 : Number(S.hot);
  const q = SH.box(W / 2, H * 0.17, W * 0.94, 440, SH.txt(120, "#fff", { lineHeight: 1.05, whiteSpace: "normal", textShadow: "0 10px 0 rgba(0,0,0,.5)" }, "heavy"));
  const els = lines.map((s, i) => {
    const e = K.div({ position: "relative", display: "block", left: "0px", top: "0px", color: i === hot ? C.yellow : "#fff",
      fontSize: SH.fit(s.toUpperCase(), W * 0.92, 130, 60, "heavy") + "px", textAlign: "center" }, q);
    e.textContent = s.toUpperCase();
    return e;
  });
  gsap.set(els, { autoAlpha: 0 });
  tl.fromTo(els, { y: 200, autoAlpha: 0, scale: 1.5 }, { y: 0, autoAlpha: 1, scale: 1, duration: 0.45, ease: "back.out(1.7)", stagger: 0.2, immediateRender: false }, 0.1);
  tl.to(q, { autoAlpha: 0, y: -100, duration: T.ex, ease: "power2.in" }, T.exitAt);
  const items = (S.items || []).slice(0, 4), n = items.length, cw = n >= 4 ? 240 : 300, sp = cw + 22;
  items.forEach((it, i) => {
    const x = W / 2 - ((n - 1) * sp) / 2 + i * sp, y = H * 0.545;
    const c = SH.box(x, y, cw, 520, { background: "rgba(255,255,255,.96)", borderRadius: "40px", boxShadow: "0 26px 50px rgba(0,0,0,.5)" });
    if (P.images[i]) SH.pic(P.images[i], { left: "4%", top: "4%", width: "92%", height: "62%" }, c);
    const nm = K.div(SH.txt(n >= 4 ? 38 : 44, "#14141c", { left: "0px", top: "72%", width: "100%", whiteSpace: "normal", padding: "0 12px", boxSizing: "border-box", lineHeight: 1.05 }), c);
    nm.textContent = String(it.name || "").toUpperCase();
    const badge = SH.box(54, 52, 92, 92, SH.txt(64, "#fff", { background: [C.red, "#0b3d91", "#1faa59", C.fire][i % 4], borderRadius: "50%", paddingTop: "12px", boxSizing: "border-box" }), c);
    badge.textContent = String(i + 1);
    SH.pop(tl, c, { y: 900, rotation: 18 * (i - 1), scale: 0.5 }, { y: 0, rotation: 3 * (i - 1), scale: 1, duration: 0.6, ease: "back.out(1.5)" }, 0.55 + i * 0.22);
    K.alive(tl, c, { y: -18, rotation: 0 }, 1.3 + i * 0.1, T.exitAt, 0.7);
    tl.to(c, { y: 900, autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
  });
  if (S.chip) {
    const text = String(S.chip).toUpperCase();
    const ch = SH.chip(text, W / 2, H * 0.78, Math.min(W * 0.92, 140 + text.length * 44), 120, C.yellow, "#14141c", 66, K.stage);
    SH.pop(tl, ch, { scale: 0, rotation: 8 }, { scale: 1, rotation: -2, duration: 0.5, ease: "elastic.out(1,0.55)" }, 1.4);
    K.alive(tl, ch, { scale: 1.05 }, 2.0, T.exitAt, 0.5);
    tl.to(ch, { autoAlpha: 0, scale: 0.6, duration: T.ex, ease: "power2.in" }, T.exitAt);
  }
};
