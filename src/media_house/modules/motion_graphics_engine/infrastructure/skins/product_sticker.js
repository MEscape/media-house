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
  const iw = hero ? (tall ? 1000 : 1500) : 1000, ih = hero ? (tall ? (name ? 800 : 1400) : (name ? 760 : 900)) : 700;
  /* hero: the product in the upper 80 % of the frame (any aspect), the name plate under it */
  /* a Short's card leaves the caption band (58-72 % of the height) free: the product sits above it,
     the name and the price under it */
  const hs = hero ? (tall ? Math.min(P.w * 0.94 / iw, P.h * (name ? 0.44 : 0.8) / ih) : Math.min(P.w * 0.82 / iw, P.h * (name ? 0.72 : 0.84) / ih)) : 1;
  const top0 = hero ? (tall ? P.h * 0.09 : P.h * 0.06) : 0;
  const plateTop = tall ? P.h * 0.745 : top0 + ih * hs + P.h * 0.02;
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
    const plate = K.div({ left: P.w * 0.05 + "px", top: plateTop + "px", width: P.w * 0.9 + "px", height: "130px" });
    const t = K.letters(plate, name, { fontFamily: K.font("body"), fontSize: name.length > 18 ? "76px" : "92px", color: C.white,
      textShadow: "0 6px 0 #000, 0 0 26px rgba(255,170,40,.55)", letterSpacing: "1px" }, R);
    Object.assign(t.wrap.style, { position: "absolute", left: "0px", top: "0px", width: "100%", height: "100%" });
    tl.set(t.out, { opacity: 0 }, 0);  // hidden until the product has landed
    t.out.forEach((ch, i) => tl.fromTo(ch, { y: 40, opacity: 0 }, { y: 0, opacity: 1, duration: 0.32, ease: "back.out(2)", immediateRender: false }, S + 0.15 + i * 0.025));
    tl.to(plate, { opacity: 0, y: 30, duration: T.ex * 0.8, ease: "power2.in" }, T.exitAt);
  }
  /* a Short's card carries its place and its price: the rank slams in top left with the product, the
     price chip pops under the name when it is said */
  const rank = hero && P.content.rank ? "#" + P.content.rank : "";
  if (rank) {
    const badge = K.div({ left: P.w * 0.05 + "px", top: P.h * 0.04 + "px", width: "420px", height: "230px", color: C.yellow,
      fontFamily: K.font("display"), fontSize: "230px", lineHeight: "230px", textShadow: "0 10px 0 #000, 0 0 40px rgba(255,170,40,.6)" });
    badge.textContent = rank;
    tl.set(badge, { opacity: 0, scale: 2.8, rotation: -14, transformOrigin: "20% 50%" }, 0);
    tl.to(badge, { opacity: 1, scale: 1, rotation: -6, duration: 0.2, ease: "power4.in" }, S - 0.02);
    tl.to(badge, { scale: 1.1, duration: 0.12, ease: "power2.out" }, S + 0.2);
    tl.to(badge, { scale: 1, duration: 0.3, ease: "elastic.out(1, 0.5)" }, S + 0.32);
    tl.to(badge, { opacity: 0, y: -40, duration: T.ex * 0.7, ease: "power2.in" }, T.exitAt);
  }
  /* the price lives inside the card: a starburst that pops on the spoken price and counts up */
  const price = hero && P.content.price ? String(P.content.price) : "";
  if (price) {
    const num = K.parseNumber(price);
    const bx = P.w * 0.76, by = P.h * (tall ? 0.5 : 0.62), R = tall ? 190 : 150;
    const sb = K.div({ left: (bx - R) + "px", top: (by - R) + "px", width: (R * 2) + "px", height: (R * 2) + "px" });
    sb.innerHTML = SH.burst(R, 14, C.yellow, "#14141c");
    const val = K.div(SH.txt(Math.round(R * 0.62), "#14141c", { left: "0px", top: Math.round(R * 0.62) + "px", width: "100%" }, "heavy"), sb);
    const eur = K.div(SH.txt(Math.round(R * 0.27), C.red, { left: "0px", top: Math.round(R * 1.38) + "px", width: "100%" }), sb);
    eur.textContent = "EURO";
    const at = Math.min(S + 1.1, Math.max(S + 0.4, T.exitAt - 1.0));
    gsap.set(sb, { autoAlpha: 0 });
    if (num) {
      const cnt = { v: 0 }, shown = (v) => v.toFixed(num.dec).replace(".", ",");
      val.textContent = shown(0);
      tl.fromTo(cnt, { v: 0 }, { v: num.num, duration: 0.6, ease: "power2.out", immediateRender: false, onUpdate: () => { val.textContent = shown(cnt.v); } }, at + 0.1);
    } else val.textContent = price;
    SH.pop(tl, sb, { scale: 0, rotation: -80, autoAlpha: 0 }, { scale: 1, rotation: -10, autoAlpha: 1, duration: 0.7, ease: "elastic.out(1,0.5)" }, at);
    K.shake(tl, G, at + 0.12, 8, 5, 0.03);
    K.alive(tl, sb, { scale: 1.08, rotation: -6 }, at + 0.75, T.exitAt, 1.0);
    tl.to(sb, { scale: 0, rotation: 60, autoAlpha: 0, duration: T.ex * 0.8, ease: "back.in(1.6)" }, T.exitAt);
  }
  tl.to(wrap, { x: P.seed % 2 ? 900 : -900, rotation: tilt + (P.seed % 2 ? 22 : -22), scaleX: 1.3, scaleY: 0.85, duration: T.ex, ease: "power3.in" }, T.exitAt);
};
