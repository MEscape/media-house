/* silhouette_teaser: the next product as a black silhouette with a pulsing rim light and a "?":
   floats up, sways, the rank numeral sits outlined beside it; leaves by sliding off with a flick. */
SKINS.silhouette_teaser = (P, K, tl) => {
  const C = P.colors, c = P.content, R = K.rng(P.seed), T = K.timing(0.45), S = T.imp;
  if (!P.images.length) return;
  const iw = 1000, ih = 640, fit = K.fit(iw + 300, ih + 160, "center"), G = fit.g;
  const num = c.rank ? K.div({ left: "20px", top: "-10px", width: "420px", textAlign: "center", fontFamily: K.font("heavy"), fontSize: "520px", lineHeight: "560px", color: "transparent",
    webkitTextStroke: "7px " + C.white, opacity: 0.9 }, G) : null;
  if (num) num.textContent = String(c.rank);
  const wrap = K.div({ left: "300px", top: "60px", width: iw + "px", height: ih + "px" }, G);
  const glow = K.div({ left: "100px", top: "120px", width: (iw - 200) + "px", height: (ih - 240) + "px", borderRadius: "50%", background: `radial-gradient(circle, ${C.red}aa 0, transparent 68%)`, filter: "blur(30px)" }, wrap);
  const img = document.createElement("img"); img.src = P.images[0]; img.className = "abs";
  Object.assign(img.style, { width: iw + "px", height: ih + "px", objectFit: "contain",
    filter: `brightness(0) drop-shadow(0 0 3px ${C.white}) drop-shadow(0 0 18px ${C.red}) drop-shadow(8px 14px 0 rgba(0,0,0,.45))` });
  wrap.appendChild(img);
  const q = K.div({ left: (iw - 260) + "px", top: "-30px", width: "200px", textAlign: "center", fontFamily: K.font("display"), fontSize: "230px", lineHeight: "230px", color: C.yellow,
    webkitTextStroke: "14px " + C.black, paintOrder: "stroke fill", textShadow: "0 12px 0 rgba(0,0,0,.45)" }, wrap);
  q.textContent = "?";
  tl.set(wrap, { y: 160, scale: 0.7, rotation: -8, opacity: 0, transformOrigin: "50% 60%" }, 0);
  tl.to(wrap, { y: 0, scale: 1.06, rotation: 2, opacity: 1, duration: S + 0.22, ease: "power3.out" }, 0);
  tl.to(wrap, { scale: 1, rotation: 0, duration: 0.4, ease: "elastic.out(1, 0.5)" }, S + 0.22);
  if (num) { tl.set(num, { x: -140, opacity: 0, scale: 0.7, transformOrigin: "50% 60%" }, 0); tl.to(num, { x: 0, opacity: 0.9, scale: 1, duration: 0.5, ease: "expo.out" }, S + 0.1);
    K.alive(tl, num, { x: -14, rotation: -1.5 }, S + 0.7, T.exitAt, 1.1); tl.to(num, { y: -300, opacity: 0, duration: T.ex, ease: "power3.in" }, T.exitAt); }
  tl.set(q, { scale: 0, rotation: -25 }, 0); tl.to(q, { scale: 1, rotation: 8, duration: 0.35, ease: "back.out(3)" }, S + 0.3);
  K.alive(tl, q, { rotation: -6, scale: 1.12 }, S + 0.8, T.exitAt, 0.45);
  K.alive(tl, glow, { opacity: 0.35, scale: 1.12 }, S + 0.3, T.exitAt, 0.7);
  K.alive(tl, img, { y: -16, rotation: 1.2 }, S + 0.6, T.exitAt, 1.0);
  tl.to(wrap, { x: 1100, rotation: 12, scaleX: 1.25, scaleY: 0.85, duration: T.ex, ease: "power3.in" }, T.exitAt);
};
