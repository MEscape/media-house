/* sc_class_mosaic: one article per class as a mosaic of cards on the black grid. Spec: {tiles:[{label, title, pic}] (lowest class
   first, at most four; pic = index into the pictures or -1), focus: index of the spoken class (-2: none yet, the overview),
   chips?: [text] (the rules said next, two at most), ribbon?: text (the overview's ribbon, e.g. "4 Kategorien"), beats?: [local s]}
   (pictures: one per tile that has one).  All four cards sit blurred and dim in a 2x2 mosaic; when the speaker reaches a class
   its card un-blurs and takes the focus (steps forward, grows, turns straight), the others stay soft behind it; its label and
   name land as the channel's red rank badge and yellow chip.  The same mosaic comes back at every class, so the cut between
   two of them reads as one object whose focus moves on.  Full-screen: the caption band (60-74 %) stays free. */
SKINS.sc_class_mosaic = (P, K, tl) => {
  const C = P.colors, S = (P.content && P.content.scene) || {}, T = K.timing(0.5), W = P.w, H = P.h;
  const tiles = (S.tiles || []).slice(0, 4), n = tiles.length;
  if (!n) return;
  const none = Number(S.focus) < 0, focus = none ? -1 : Math.min(Number(S.focus), n - 1);
  const R = K.rng(P.seed);
  K.ground(tl, T.imp * 0.3, T);
  const cw = 440, ch = 480, gx = 26, gy = 26, top = H * 0.205;
  const pos = (i) => ({ x: W / 2 + (i % 2 ? 1 : -1) * (cw / 2 + gx / 2), y: top + Math.floor(i / 2) * (ch + gy) });
  const SOFT = "blur(13px) brightness(.62)", SHARP = "blur(0px) brightness(1)";
  const card = (i) => {
    const t = tiles[i], p = pos(i);
    const c = SH.box(p.x, p.y, cw, ch, { background: "#ffffff", borderRadius: "38px", boxShadow: "0 24px 46px rgba(0,0,0,.55)", filter: SOFT });
    if (t.pic != null && t.pic >= 0 && P.images[t.pic]) SH.pic(P.images[t.pic], { left: "5%", top: "5%", width: "90%", height: "90%" }, c);
    return c;
  };
  const order = [...Array(n).keys()].filter((i) => i !== focus);
  if (focus >= 0) order.push(focus); /* the spoken one is on top */
  const els = {};
  order.forEach((i, k) => {
    const c = card(i), p = pos(i), tilt = (i % 2 ? 1 : -1) * (2 + (i % 3));
    els[i] = c;
    SH.pop(tl, c, { y: 700, scale: 0.55, rotation: tilt * 5, autoAlpha: 0 }, { y: 0, scale: 0.94, rotation: tilt, autoAlpha: 1, duration: 0.5, ease: "back.out(1.3)" }, 0.08 + k * 0.07);
    if (i !== focus) K.alive(tl, c, { y: -14 + (i % 2) * 28, rotation: tilt * 0.5 }, 0.7 + i * 0.12, T.exitAt, 1.1 + i * 0.1);
  });
  if (none) {
    /* the overview: only soft cards and the ribbon with the count */
    const text = String(S.ribbon || "").toUpperCase();
    if (text) {
      const rw = Math.min(W * 0.86, 160 + text.length * 44), rb = SH.chip(text, W / 2, H * 0.075, rw, 118, C.red, "#ffffff", 70);
      SH.pop(tl, rb, { y: -300, rotation: -8, scale: 0.6, autoAlpha: 0 }, { y: 0, rotation: -2, scale: 1, autoAlpha: 1, duration: 0.5, ease: "back.out(1.7)" }, 0.45);
      SH.shake(tl, 0.7, 7, 0.14);
      tl.to(rb, { y: -300, autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
    }
  } else {
    const c = els[focus], p = pos(focus), fx = W / 2, fy = H * 0.345, sc = 1.72;
    /* it steps forward and un-blurs: this is the moment the class is named */
    tl.to(c, { x: fx - p.x, y: fy - p.y, scale: sc, rotation: 0, filter: SHARP, duration: 0.55, ease: "power3.out" }, 0.38);
    SH.shake(tl, 0.78, 8, 0.14);
    K.sparks(tl, K.stage, fx, fy + (ch * sc) / 2 - 30, 0.8, 14, R, [C.yellow, "#ffffff"], { v: 360, vr: 260, life: 0.5, lr: 0.35, a0: -0.2, a1: -2.9 });
    K.alive(tl, c, { y: (fy - p.y) - 12, rotation: 0.8 }, 1.1, T.exitAt, 1.2);
    /* its rank badge (the class label) and its name, the channel's red and yellow */
    const lab = String(tiles[focus].label || "").toUpperCase(), title = String(tiles[focus].title || "").toUpperCase();
    const bw = Math.max(190, lab.length * 100 + 60);
    const badge = SH.chip(lab, fx - (cw * sc) / 2 + bw / 2 - 20, fy - (ch * sc) / 2 + 20, bw, 150, C.red, "#ffffff", 120);
    SH.pop(tl, badge, { scale: 0, rotation: -24, autoAlpha: 0 }, { scale: 1, rotation: -6, autoAlpha: 1, duration: 0.45, ease: "back.out(2)" }, 0.85);
    K.sparks(tl, K.stage, fx - (cw * sc) / 2 + 80, fy - (ch * sc) / 2 + 40, 0.95, 8, R, [C.red, "#ffffff"], { v: 300, vr: 220, life: 0.45, lr: 0.3, a0: -0.3, a1: -2.8 });
    tl.to(badge, { scale: 0, autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
    if (title) {
      const tw = Math.min(W * 0.92, 140 + title.length * 40), nm = SH.chip(title, fx, fy + (ch * sc) / 2 + 74, tw, 110, C.yellow, SH.INK, 64);
      SH.pop(tl, nm, { y: 300, scale: 0.5, autoAlpha: 0, rotation: 5 }, { y: 0, scale: 1, autoAlpha: 1, rotation: -2, duration: 0.45, ease: "back.out(1.7)" }, 1.0);
      tl.to(nm, { y: 300, autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
    }
    /* its rules as they are said: white chips under the name, a number rolls up from zero */
    const chips = (S.chips || []).slice(0, 2), t = SH.beats(chips.length, 1.5, Math.max(1.8, T.exitAt - 0.8));
    chips.forEach((txt, i) => {
      const text = String(txt).toUpperCase(), w = Math.min(W * 0.86, 140 + text.length * 34);
      const d = SH.chip(text, W / 2 + (i ? 40 : -40), H * 0.805 + i * 112, w, 96, "#ffffff", SH.INK, 54);
      SH.pop(tl, d, { y: 400, scale: 0.4, rotation: i ? 8 : -8, autoAlpha: 0 }, { y: 0, scale: 1, rotation: i ? 2 : -2, autoAlpha: 1, duration: 0.42, ease: "back.out(1.7)" }, t[i]);
      SH.shake(tl, t[i] + 0.26, 6, 0.1);
      const num = text.match(/\d+/);
      if (num && Number(num[0]) > 1 && Number(num[0]) < 100) {
        const cnt = { v: 0 }, el = d.firstChild, target = Number(num[0]);
        tl.fromTo(cnt, { v: 0 }, { v: target, duration: 0.55, ease: "power2.out", immediateRender: false, onUpdate: () => { el.textContent = text.replace(num[0], String(Math.round(cnt.v))); } }, t[i] + 0.12);
      }
      tl.to(d, { y: 400, autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
    });
    /* it steps back into the mosaic as the next class comes */
    tl.to(c, { x: 0, y: 0, scale: 0.94, filter: SOFT, duration: 0.3, ease: "power2.in" }, T.exitAt - 0.25);
  }
  Object.values(els).forEach((c) => tl.to(c, { autoAlpha: 0, scale: 0.8, duration: T.ex, ease: "power2.in" }, T.exitAt));
};
