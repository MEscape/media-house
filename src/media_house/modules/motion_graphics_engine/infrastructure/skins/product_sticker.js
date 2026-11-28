/* product_sticker: the cut-out as a peel-off sticker: white edge, tilt, slapped on with squash,
   a diagonal shine that sweeps across the product, parallax float while it stays, flicks away. */
SKINS.product_sticker = (P, K, tl) => {
  const C = P.colors, R = K.rng(P.seed), T = K.timing(0.45), S = T.imp;
  if (!P.images.length) return;
  const z = P.zone, tilt = (R() < 0.5 ? -1 : 1) * (2 + R() * 3);
  const v = (P.content && P.content.variant) || "", hero = P.full && (v === "hero" || v === "hero_fire");
  /* hero: a full-screen card of its own (grid + embers, or a light vignette over the fireworks
     footage), the product large in the middle, the name plate under it */
  /* the grid card cuts straight to its dark ground; the fireworks card lets the burst play first */
  if (hero) K.ground(tl, v === "hero_fire" ? S : 0.3, T, { fire: v === "hero_fire" });
  const name = hero ? String(P.content.headline || "").toUpperCase() : "";
  /* a portrait frame is as tall as it is narrow: the hero box is tall too, so the product fills the
     frame's width and the block (product + name plate) is centred in its height */
  const tall = P.h > P.w;
  const iw = hero ? (tall ? 1000 : 1500) : 1000, ih = hero ? (tall ? (name ? 1240 : 1400) : (name ? 760 : 900)) : 700;
  /* hero: the product in the upper 80 % of the frame (any aspect), the name plate under it */
  const hs = hero ? (tall ? Math.min(P.w * 0.94 / iw, P.h * (name ? 0.66 : 0.8) / ih) : Math.min(P.w * 0.82 / iw, P.h * (name ? 0.72 : 0.84) / ih)) : 1;
  const top0 = hero ? (tall ? Math.max(P.h * 0.06, (P.h - ih * hs - (name ? P.h * 0.02 + 130 : 0)) / 2) : P.h * 0.06) : 0;
  const fit = hero ? { g: K.div({ left: (P.w - iw * hs) / 2 + "px", top: top0 + "px", width: iw + "px", height: ih + "px", transformOrigin: "0 0", transform: `scale(${hs})` }) } : K.fit(iw, ih, "center"), G = fit.g;
  const wrap = K.div({ left: "0px", top: "0px", width: iw + "px", height: ih + "px" }, G);
  const shadow = K.div({ left: "120px", top: (ih - 70) + "px", width: (iw - 240) + "px", height: "50px", borderRadius: "50%", background: "rgba(0,0,0,.45)", filter: "blur(16px)" }, wrap);
  const img = document.createElement("img"); img.src = P.images[0]; img.className = "abs";
  Object.assign(img.style, { width: iw + "px", height: (ih - 40) + "px", objectFit: "contain",
    filter: "drop-shadow(6px 6px 0 #fff) drop-shadow(-6px -6px 0 #fff) drop-shadow(6px -6px 0 #fff) drop-shadow(-6px 6px 0 #fff) drop-shadow(0 20px 22px rgba(0,0,0,.5))" });
  wrap.appendChild(img);
  const shine = K.div({ left: "0px", top: "0px", width: iw + "px", height: (ih - 40) + "px", mixBlendMode: "screen", opacity: 0.85,
    background: "linear-gradient(105deg, transparent 0%, transparent 40%, rgba(255,255,255,.9) 50%, transparent 60%, transparent 100%) -150% 0 / 220% 100% no-repeat",
    WebkitMaskImage: `url(${P.images[0]})`, maskImage: `url(${P.images[0]})`, WebkitMaskSize: "contain", maskSize: "contain", WebkitMaskRepeat: "no-repeat", maskRepeat: "no-repeat", WebkitMaskPosition: "center", maskPosition: "center" }, wrap);
  tl.set(wrap, { scale: 1.8, rotation: tilt - 14, opacity: 0, transformOrigin: "50% 60%" }, 0);
  const a0 = Math.min(0.16, S);
  tl.to(wrap, { scale: 0.92, scaleY: 0.82, rotation: tilt, opacity: 1, duration: a0, ease: "power4.in" }, S - a0);
  tl.to(wrap, { scaleX: 1, scaleY: 1, duration: 0.45, ease: "elastic.out(1, 0.4)" }, S);
  K.shake(tl, G, S, 6, 3, 0.04);
  [0.35, 1.5].forEach((d) => { tl.fromTo(shine, { backgroundPosition: "-150% 0" }, { backgroundPosition: "250% 0", duration: 0.7, ease: "power2.inOut", immediateRender: false }, S + d); });
  K.alive(tl, img, { y: -12, rotation: 1.4 }, S + 0.5, T.exitAt, 0.85);
  K.alive(tl, shadow, { scaleX: 0.88, opacity: 0.8 }, S + 0.5, T.exitAt, 0.85);
  K.sparks(tl, G, iw / 2, ih / 2, S + 0.05, 14, R, [C.yellow, C.white], { v: 300, vr: 300, life: 0.45, lr: 0.4, a0: -0.05, a1: -0.95 });
  if (name) {
    const plate = K.div({ left: P.w * 0.05 + "px", top: top0 + ih * hs + P.h * 0.02 + "px", width: P.w * 0.9 + "px", height: "130px" });
    const t = K.letters(plate, name, { fontFamily: K.font("body"), fontSize: name.length > 18 ? "76px" : "92px", color: C.white,
      textShadow: "0 6px 0 #000, 0 0 26px rgba(255,170,40,.55)", letterSpacing: "1px" }, R);
    Object.assign(t.wrap.style, { position: "absolute", left: "0px", top: "0px", width: "100%", height: "100%" });
    tl.set(t.out, { opacity: 0 }, 0);  // hidden until the product has landed
    t.out.forEach((ch, i) => tl.fromTo(ch, { y: 40, opacity: 0 }, { y: 0, opacity: 1, duration: 0.32, ease: "back.out(2)", immediateRender: false }, S + 0.15 + i * 0.025));
    tl.to(plate, { opacity: 0, y: 30, duration: T.ex * 0.8, ease: "power2.in" }, T.exitAt);
  }
  tl.to(wrap, { x: P.seed % 2 ? 900 : -900, rotation: tilt + (P.seed % 2 ? 22 : -22), scaleX: 1.3, scaleY: 0.85, duration: T.ex, ease: "power3.in" }, T.exitAt);
};
