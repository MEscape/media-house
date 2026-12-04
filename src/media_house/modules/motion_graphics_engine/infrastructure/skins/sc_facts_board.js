/* sc_facts_board: the facts of one product, popping with the spoken numbers. Spec: {title?, items:[{big, small}], beats?}
   (1 picture optional: the product floats above).  Chips (2-4) fly up from below, each on its beat, in
   alternating colours; the product pops in with a spin.  Full-screen on the grid ground. */
SKINS.sc_facts_board = (P, K, tl) => {
  const C = P.colors, S = (P.content && P.content.scene) || {}, T = K.timing(0.45), W = P.w, H = P.h;
  const items = (S.items || []).slice(0, 4);
  K.ground(tl, T.imp * 0.3, T);
  if (S.title) {
    const title = String(S.title).toUpperCase();
    const hd = SH.box(W / 2, H * 0.135, W * 0.94, 150, SH.txt(SH.fit(title, W * 0.92, 96, 50, "heavy"), C.yellow, { letterSpacing: "2px" }, "heavy"));
    hd.textContent = title;
    SH.pop(tl, hd, { y: -300, autoAlpha: 0 }, { y: 0, autoAlpha: 1, duration: 0.45, ease: "back.out(1.6)" }, 0.05);
    tl.to(hd, { autoAlpha: 0, y: -120, duration: T.ex, ease: "power2.in" }, T.exitAt);
  }
  if (P.images.length) {
    const h = SH.box(W / 2, H * 0.4, W * 0.76, W * 0.76);
    SH.pic(P.images[0], { left: "0px", top: "0px", width: "100%", height: "100%", filter: "drop-shadow(0 30px 28px rgba(0,0,0,.6))" }, h);
    SH.pop(tl, h, { scale: 0.3, rotation: -40, autoAlpha: 0, y: 500 }, { scale: 1, rotation: -4, autoAlpha: 1, y: 0, duration: 0.8, ease: "back.out(1.3)" }, 0.2);
    K.alive(tl, h, { y: -20, rotation: 3 }, 1.0, T.exitAt, 1.0);
    tl.to(h, { x: -800, rotation: -30, autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
  }
  const n = items.length, cw = n >= 4 ? 230 : 300, sp = n >= 4 ? 245 : 320, y = H * 0.73;
  const cols = [C.yellow, "#fff", C.yellow, C.red];
  const t = SH.beats(n, 0.4, Math.max(1.2, T.exitAt - 0.8));
  items.forEach((it, i) => {
    const x = W / 2 - ((n - 1) * sp) / 2 + i * sp, bg = cols[i % 4], fg = bg === C.red ? "#fff" : "#14141c";
    const c = SH.box(x, y, cw, 290, { background: bg, borderRadius: "36px", boxShadow: "0 18px 0 rgba(0,0,0,.45)" });
    const big = String(it.big), bs = SH.fit(big, cw - 24, n >= 4 ? 96 : 116, 40, "heavy");
    const a = K.div(SH.txt(bs, fg, { left: "0px", top: "28px", width: "100%" }, "heavy"), c);
    a.textContent = big;
    const b = K.div(SH.txt(n >= 4 ? 34 : 40, fg, { left: "0px", top: "170px", width: "100%", whiteSpace: "normal", padding: "0 10px", boxSizing: "border-box", lineHeight: 1.1 }), c);
    b.textContent = String(it.small || "").toUpperCase();
    SH.pop(tl, c, { y: 600, scale: 0.4, rotation: 14 * (i - 1) }, { y: 0, scale: 1, rotation: 2 * (i - 1), duration: 0.55, ease: "back.out(1.7)" }, t[i]);
    SH.shake(tl, t[i] + 0.3, 6, 0.12);
    tl.to(c, { y: 700, autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
  });
};
