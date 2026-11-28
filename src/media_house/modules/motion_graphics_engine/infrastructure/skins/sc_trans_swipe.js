/* sc_trans_swipe: transition (dynamic swipe). Spec: {cut?, direction?: left|right}
   Three slanted slabs sweep across as one layered edge: a lighter ground slab leads, a thin
   accent stripe follows, the deep ground slab covers the frame at `cut` (default: the middle).
   On the way out the order flips (deep first, accent stripe and lighter slab trailing).
   Transparent at start and end. */
SKINS.sc_trans_swipe = (P, K, tl) => {
  const S = UI.spec, T = UI.T, d = P.duration;
  const mid = Math.min(Math.max(Number(S.cut) || d / 2, 0.12), d - 0.12), end = d - 0.04;
  const sgn = S.direction === "left" ? -1 : 1;                 // +1: travels left to right
  const root = UI.full().g;
  const W = 2560, off = 2600;                                 // W covers the frame at every offset; off is out of frame
  /* back to front: [fill, offset ahead of the deep slab in px] */
  const bands = [["#23252B", 170], [T.accent, 64], ["#121317", 0]];
  bands.forEach(([fill, o]) => {
    const b = UI.el({ left: (960 - W / 2) + "px", top: "-20px", width: W + "px", height: "1120px", background: fill,
      boxShadow: o === 0 ? "0 0 60px rgba(0,0,0,.5)" : "none", opacity: 0 }, root);
    const k = { x: -sgn * off + sgn * o };
    tl.set(b, { opacity: 1, skewX: -14 * sgn, x: k.x }, 0);
    tl.fromTo(b, { x: -sgn * off + sgn * o }, { x: sgn * o, duration: mid, ease: "power3.in", immediateRender: false }, 0);
    tl.fromTo(b, { x: -sgn * o }, { x: sgn * off - sgn * o, duration: end - mid, ease: "power3.out", immediateRender: false }, mid);
    tl.set(b, { opacity: 0 }, end);
  });
};
