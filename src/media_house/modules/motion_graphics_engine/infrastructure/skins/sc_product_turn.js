/* sc_product_turn: a packshot on a card that turns in faux 3D, then flips to its facts.
   Spec + 1 image: {name, price?, facts?: [[label, value], ..], eyebrow?, beats?}
   Front: the supplied packshot fitted whole on a light card (white backgrounds blend in), with
   a light sheen that follows the turn.  The card swings in from a quarter turn and sways slowly
   (a perspective turn, no fake product sides).  With a price or facts the card flips at the beat
   (beats[0]) to its back: name, price tag, fact rows.  Without them it keeps turning gently. */
SKINS.sc_product_turn = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const ell = (s, size, fam, w) => { let x = String(s); if (UI.measure(x, size, fam) <= w) return x; while (x.length > 1 && UI.measure(x + "…", size, fam) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; };
  const facts = (Array.isArray(S.facts) ? S.facts : []).filter((r) => Array.isArray(r) && has(r[0]) && has(r[1])).slice(0, 5);
  const pp = has(S.price) ? UI.parse(S.price) : null;
  const price = has(S.price) ? (pp && isFinite(pp.num) ? UI.money(pp.num) : String(S.price)) : "";
  const back = !!(price || facts.length);
  const W = 520, H = 620, pad = 36, inner = W - pad * 2;
  const G = UI.el({ left: "0px", top: "0px", width: W + "px", height: (H + 40) + "px" }, UI.room(W, H + 40).g);
  const dir = P.side === "left" ? 1 : -1;
  const shadow = UI.el({ left: (W / 2 - 200) + "px", top: (H + 4) + "px", width: "400px", height: "40px", borderRadius: "50%",
    background: "radial-gradient(ellipse at 50% 50%, rgba(0,0,0,.6), rgba(0,0,0,0) 70%)" }, G);
  const face = (bg) => UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px", borderRadius: T.r.xl + "px", background: bg, boxShadow: T.shadow,
    overflow: "hidden", transformOrigin: "50% 50%", backfaceVisibility: "hidden" }, G);
  /* front */
  const front = face(L.card);
  const nameT = String(S.name || "").trim();
  const im = UI.el({ left: "36px", top: "36px", width: (W - 72) + "px", height: (H - 150) + "px" }, front, "img");
  im.style.objectFit = "contain";
  if ((P.images || [])[0]) im.src = P.images[0];
  const fs = UI.fitSize(nameT, inner, 30, 18, UI.F.bold);
  UI.hairline(front, pad, H - 96, inner, { color: L.line });
  if (has(S.eyebrow)) UI.label(front, ell(String(S.eyebrow).toUpperCase(), 15, UI.F.bold, inner), pad, H - 82, { size: 15, color: L.ink3 });
  UI.text(front, ell(nameT, fs, UI.F.bold, inner), { left: pad + "px", top: (H - (has(S.eyebrow) ? 58 : 70)) + "px", fontSize: fs + "px", color: L.ink, letterSpacing: "-0.01em" });
  const sheen = UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px", mixBlendMode: "screen",
    background: "linear-gradient(105deg, rgba(255,255,255,0) 35%, rgba(255,255,255,.55) 50%, rgba(255,255,255,0) 65%) 0 0 / 260% 100% no-repeat" }, front);
  /* back */
  let bk = null;
  if (back) {
    bk = face(T.surfaceSolid);
    let y = 44;
    if (has(S.eyebrow)) { UI.label(bk, ell(String(S.eyebrow).toUpperCase(), 17, UI.F.bold, inner), pad, y, { size: 17, color: T.accent }); y += 36; }
    const ns = UI.fitSize(nameT, inner, 44, 24, UI.F.bold);
    UI.text(bk, ell(nameT, ns, UI.F.bold, inner), { left: pad + "px", top: y + "px", fontSize: ns + "px", letterSpacing: "-0.01em" });
    y += Math.round(ns * 1.25) + 16;
    if (price) {
      const pw = Math.ceil(UI.measure(price, 36, UI.F.bold)) + 40;
      const tag = UI.el({ left: pad + "px", top: y + "px", width: pw + "px", height: "62px", borderRadius: T.r.md + "px", background: T.accent }, bk);
      UI.text(tag, price, { left: "0px", top: "0px", width: pw + "px", height: "62px", lineHeight: "62px", textAlign: "center", fontSize: "36px", color: "#111", fontVariantNumeric: "tabular-nums" });
      y += 62 + 28;
    }
    const rowH = Math.min(64, Math.floor((H - y - 30) / Math.max(1, facts.length)));
    facts.forEach((r, i) => {
      const ry = y + i * rowH;
      UI.hairline(bk, pad, ry, inner, { color: T.line2 });
      const v = String(r[1]), vs = UI.fitSize(v, inner * 0.5, 26, 16, UI.F.bold), vw = Math.ceil(UI.measure(v, vs, UI.F.bold));
      UI.text(bk, ell(String(r[0]), 21, UI.F.regular, inner - vw - 20), { left: pad + "px", top: (ry + rowH / 2 - 14) + "px", fontSize: "21px", fontFamily: UI.F.regular, color: T.ink2 });
      UI.text(bk, ell(v, vs, UI.F.bold, inner * 0.5), { left: (W - pad - Math.min(vw, inner * 0.5)) + "px", top: (ry + rowH / 2 - vs * 0.66) + "px", fontSize: vs + "px", fontVariantNumeric: "tabular-nums" });
    });
  }
  /* turn: rot = card angle in degrees (0 = front faces the camera, 180 = back) */
  const st = { rot: dir * -80 };
  const render = () => {
    const a = st.rot, showBack = bk && Math.cos(a * Math.PI / 180) < 0;
    front.style.transform = `perspective(1400px) rotateY(${a}deg)`;
    front.style.visibility = showBack ? "hidden" : "visible";
    if (bk) { bk.style.transform = `perspective(1400px) rotateY(${a - 180}deg)`; bk.style.visibility = showBack ? "visible" : "hidden"; }
    sheen.style.backgroundPosition = `${50 + a * 1.2}% 0`;
    shadow.style.transform = `scaleX(${0.55 + 0.45 * Math.abs(Math.cos(a * Math.PI / 180))})`;
  };
  render();
  const flip = back ? UI.beats(1, Math.max(t.imp + 0.9, t.inAt + 1.4), t.exitAt - 0.9)[0] : t.exitAt;
  tl.set([front, shadow].concat(bk ? [bk] : []), { opacity: 0 }, 0);
  tl.to([front, shadow].concat(bk ? [bk] : []), { opacity: 1, duration: 0.3, ease: "power2.out" }, t.inAt);
  tl.to(st, { rot: dir * 10, duration: 0.9, ease: "expo.out", onUpdate: render }, t.inAt);
  const sway = flip - 0.5 - (t.inAt + 0.9);
  if (sway > 0.4) tl.to(st, { rot: dir * -12, duration: sway, ease: "sine.inOut", onUpdate: render }, t.inAt + 0.9);
  if (back) {
    tl.to(st, { rot: dir * -180, duration: 0.8, ease: "power3.inOut", onUpdate: render }, flip - 0.4);
    const h = t.exitAt - (flip + 0.4);
    if (h > 0.6) tl.to(st, { rot: dir * -172, duration: h, ease: "sine.inOut", onUpdate: render }, flip + 0.4);
  }
  UI.leave(tl, G, { dy: -12 });
};
