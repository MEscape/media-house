/* url_card: an address typed into a browser bar, character by character with a bounce, caret
   blinking, marker stroke drawn under it when done. */
SKINS.url_card = (P, K, tl) => {
  const C = P.colors, c = P.content, R = K.rng(P.seed), T = K.timing(0.45), S = T.imp;
  const url = c.headline || "";
  const fs = url.length > 28 ? 56 : url.length > 20 ? 68 : 82, W = Math.max(760, Math.min(1500, url.length * fs * 0.52 + 200)), H = 190;
  const fit = K.fit(W + 80, H + 140, "center"), G = fit.g;
  const bar = K.div({ left: "40px", top: "90px", width: W + "px", height: H + "px" }, G);
  const plate = K.plate(bar, W, H, C.black, R, { r: 44, wob: 5, edge: 10, line: 7 });
  const tab = K.div({ left: "70px", top: "-24px", padding: "4px 22px 2px", background: C.red, border: "5px solid " + C.black, borderRadius: "8px", transformOrigin: "0 100%" }, bar);
  K.div({ position: "relative", fontFamily: K.font("body"), fontSize: "30px", letterSpacing: "5px", color: C.white, textTransform: "uppercase" }, tab).textContent = c.eyebrow || "LINK";
  const dot = K.div({ left: "52px", top: (H / 2 - 17) + "px", width: "34px", height: "34px", borderRadius: "50%", background: C.yellow, boxShadow: "0 0 0 5px " + C.black }, bar);
  const text = K.div({ left: "118px", top: (H / 2 - fs * 0.62) + "px", width: (W - 150) + "px", whiteSpace: "nowrap", fontFamily: K.font("heavy"), fontSize: fs + "px", lineHeight: (fs * 1.25) + "px", color: C.white }, bar);
  const chars = [];
  for (const ch of url) { const s = document.createElement("span"); s.style.display = "inline-block"; s.style.whiteSpace = "pre"; s.textContent = ch; text.appendChild(s); chars.push(s); }
  const caret = K.div({ left: "0px", top: (H / 2 - fs * 0.55) + "px", width: "10px", height: (fs * 1.1) + "px", background: C.yellow }, bar);
  const step = Math.min(0.06, Math.max(0.025, 1.3 / Math.max(chars.length, 1)));
  tl.set(bar, { y: 70, scale: 0.85, opacity: 0, transformOrigin: "50% 50%" }, 0);
  tl.to(bar, { y: 0, scale: 1, opacity: 1, duration: 0.35, ease: "back.out(1.8)" }, Math.max(0, S - 0.2));
  tl.set(tab, { x: -50, opacity: 0, rotation: -10 }, 0); tl.to(tab, { x: 0, opacity: 1, rotation: -3, duration: 0.25, ease: "back.out(2.4)" }, S);
  tl.set(dot, { scale: 0 }, 0); tl.to(dot, { scale: 1, duration: 0.25, ease: "back.out(3)" }, S + 0.05);
  chars.forEach((s, i) => { tl.set(s, { opacity: 0, y: 18, scale: 0.6 }, 0); tl.to(s, { opacity: 1, y: 0, scale: 1, duration: 0.14, ease: "back.out(2.6)" }, S + 0.3 + i * step); });
  const x0 = 118, per = fs * 0.5;
  tl.set(caret, { x: x0 }, 0);
  chars.forEach((s, i) => tl.set(caret, { x: x0 + (i + 1) * per }, S + 0.3 + i * step + 0.02));
  const doneAt = S + 0.3 + chars.length * step;
  K.alive(tl, caret, { opacity: 0.1 }, S + 0.3, T.exitAt, 0.28);
  const mk = K.marker(bar, 110, H - 8, Math.min(W - 160, chars.length * per), 22, C.yellow, R);
  tl.set(mk, { scaleX: 0 }, 0); tl.to(mk, { scaleX: 1, duration: 0.4, ease: "power3.out" }, doneAt + 0.05);
  tl.to(bar, { scale: 1.04, duration: 0.12, yoyo: true, repeat: 1, ease: "power2.out" }, doneAt);
  K.sparks(tl, G, W - 20, H / 2 + 90, doneAt, 14, R, [C.yellow, C.fire], { v: 220, vr: 260, life: 0.45, lr: 0.4, a0: -0.1, a1: -0.8 });
  K.alive(tl, bar, { y: -5, rotation: 0.5 }, doneAt + 0.3, T.exitAt, 1.0);
  K.boil(tl, plate.all.map((el) => ({ el, variants: plate.variants })), S + 0.4, T.exitAt, 0.14);
  tl.to(bar, { y: 90, scaleX: 0.7, opacity: 0, duration: T.ex, ease: "power3.in" }, T.exitAt);
};
