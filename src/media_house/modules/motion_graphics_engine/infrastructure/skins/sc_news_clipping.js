/* sc_news_clipping: a newspaper clipping beside the speaker (clean print, no dot texture).
   Spec + 0..1 image: {headline, source?, date?, sub?, mark?, beats?}
   Off-white newsprint card cut with straight edges at a slight tilt: a masthead line (source in
   small caps, date right, double rule), the headline set large in up to three measured lines, an
   optional photo printed in greyscale, an optional standfirst (two lines).  mark: true (or a
   word of the headline) sweeps an accent highlighter across the headline line that holds it on
   the impact. */
SKINS.sc_news_clipping = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const img = !!(P.images || [])[0];
  const wrap = (s, size, fam, maxW) => {
    const words = String(s).split(/\s+/).filter(Boolean), out = []; let cur = "";
    for (const w of words) { const nx = cur ? cur + " " + w : w; if (cur && UI.measure(nx, size, fam) > maxW) { out.push(cur); cur = w; } else cur = nx; }
    if (cur) out.push(cur); return out;
  };
  const ell = (s, size, fam, w) => { let x = String(s); if (UI.measure(x, size, fam) <= w) return x; while (x.length > 1 && UI.measure(x + "…", size, fam) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; };
  const ellT = (s, size, w) => { let x = String(s); if (UI.measure(x, size, UI.F.bold, 0.16) <= w) return x; while (x.length > 1 && UI.measure(x + "…", size, UI.F.bold, 0.16) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; };
  const fitLines = (s, maxW, max, min, maxLines, fam) => {
    let size = max, ls = wrap(s, size, fam, maxW);
    while (size > min && (ls.length > maxLines || ls.some((l) => UI.measure(l, size, fam) > maxW))) { size -= 1; ls = wrap(s, size, fam, maxW); }
    if (ls.length > maxLines) { ls = ls.slice(0, maxLines - 1).concat([ls.slice(maxLines - 1).join(" ")]); }
    return { size, lines: ls.map((l) => ell(l, size, fam, maxW)) };
  };
  const W = 540, pad = 30, inner = W - pad * 2;
  const head = fitLines(String(S.headline || "").trim(), inner, img ? 40 : 48, 24, 3, UI.F.bold);
  const hlh = Math.round(head.size * 1.14);
  const sub = has(S.sub) ? fitLines(String(S.sub).trim(), inner, 21, 16, 2, UI.F.regular) : null;
  const slh = sub ? Math.round(sub.size * 1.45) : 0;
  const mastH = 54, picH = img ? 250 : 0;
  const H = mastH + 18 + head.lines.length * hlh + (img ? 20 + picH : 0) + (sub ? 16 + sub.lines.length * slh : 0) + pad;
  const R = UI.room(W + 20, H + 20), G = R.g;
  const tilt = P.side === "left" ? 1.5 : -1.5;

  const card = UI.el({ left: "10px", top: "10px", width: W + "px", height: H + "px", background: L.bg, borderRadius: "2px",
    boxShadow: "0 22px 44px rgba(0,0,0,.45), 0 3px 8px rgba(0,0,0,.28)", transformOrigin: "50% 50%" }, G);
  /* paper tone: a faint top light, nothing patterned */
  UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px", background: "linear-gradient(170deg, rgba(255,255,255,.55), rgba(255,255,255,0) 45%, rgba(0,0,0,.04))" }, card);
  const src = has(S.source) ? String(S.source).trim().toUpperCase() : "";
  const date = has(S.date) ? String(S.date).trim() : "";
  const dW = date ? Math.ceil(UI.measure(date, 17, UI.F.regular)) : 0;
  const parts = [];
  if (src) parts.push(UI.text(card, ellT(src, 18, inner - dW - 24), { left: pad + "px", top: "22px", fontSize: "18px", letterSpacing: "0.16em", color: L.ink }));
  if (date) parts.push(UI.text(card, date, { left: (W - pad - dW) + "px", top: "23px", fontSize: "17px", fontFamily: UI.F.regular, color: L.ink2 }));
  const r1 = UI.hairline(card, pad, mastH, inner, { color: L.ink, h: 2 }), r2 = UI.hairline(card, pad, mastH + 5, inner, { color: L.ink3 });
  let y = mastH + 18;
  const hEls = head.lines.map((l, i) => UI.text(card, l, { left: pad + "px", top: (y + i * hlh) + "px", fontSize: head.size + "px", lineHeight: hlh + "px", color: L.ink, letterSpacing: "-0.015em" }));
  /* highlighter: on the line holding `mark` (true: the first line) */
  let hl = null;
  if (S.mark) {
    const want = String(S.mark).toLowerCase();
    let li = S.mark === true ? 0 : head.lines.findIndex((l) => l.toLowerCase().includes(want));
    if (li < 0) li = 0;
    const lw = UI.measure(head.lines[li], head.size, UI.F.bold);
    hl = UI.el({ left: (pad - 6) + "px", top: (y + li * hlh + hlh * 0.18) + "px", width: (lw + 12) + "px", height: Math.round(hlh * 0.78) + "px",
      background: T.accent, opacity: 0.85, mixBlendMode: "multiply", borderRadius: "3px", transformOrigin: "0 50%" }, card);
    card.insertBefore(hl, hEls[0]);
  }
  y += head.lines.length * hlh;
  let pic = null;
  if (img) {
    y += 20;
    pic = UI.el({ left: pad + "px", top: y + "px", width: inner + "px", height: picH + "px", filter: "grayscale(1) contrast(1.08) brightness(1.02)" }, card, "img");
    pic.style.objectFit = "cover"; pic.src = P.images[0];
    y += picH;
  }
  const sEls = [];
  if (sub) { y += 16; sub.lines.forEach((l, i) => sEls.push(UI.text(card, l, { left: pad + "px", top: (y + i * slh) + "px", fontSize: sub.size + "px", lineHeight: slh + "px", fontFamily: UI.F.regular, color: L.ink2 }))); }

  /* choreography */
  tl.set(card, { opacity: 0, y: 26, rotation: tilt * 2.5 }, 0);
  tl.to(card, { opacity: 1, duration: 0.25, ease: "power2.out" }, t.inAt);
  tl.to(card, { y: 0, rotation: tilt, duration: 0.7, ease: "expo.out" }, t.inAt);
  parts.forEach((e, i) => UI.enter(tl, e, t.inAt + 0.15 + i * 0.06, "rise", { d: 0.45, dy: 6 }));
  [r1, r2].forEach((r) => { tl.set(r, { scaleX: 0 }, 0); tl.to(r, { scaleX: 1, duration: 0.6, ease: "expo.out" }, t.inAt + 0.2); });
  const h0 = Math.max(t.inAt + 0.25, t.imp - 0.3);
  hEls.forEach((e, i) => UI.enter(tl, e, h0 + i * 0.08, "maskUp", { d: 0.5 }));
  if (pic) { tl.set(pic, { opacity: 0 }, 0); tl.to(pic, { opacity: 1, duration: 0.6, ease: "power2.out" }, h0 + 0.2); }
  sEls.forEach((e, i) => UI.enter(tl, e, h0 + 0.3 + i * 0.06, "rise", { d: 0.45, dy: 6 }));
  if (hl) {
    const at = UI.beats(1, t.imp + 0.35, t.exitAt - 0.6)[0];
    tl.set(hl, { scaleX: 0 }, 0);
    tl.to(hl, { scaleX: 1, duration: 0.5, ease: "power2.inOut" }, at);
  }
  const f0 = t.inAt + 0.9;
  if (t.exitAt - f0 > 0.8) tl.to(card, { y: -4, duration: t.exitAt - f0, ease: "sine.inOut" }, f0);
  UI.leave(tl, card, { dy: -12 });
};
