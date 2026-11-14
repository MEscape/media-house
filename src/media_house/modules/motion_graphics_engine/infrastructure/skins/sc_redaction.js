/* sc_redaction: a redacted line that teases a later reveal. Spec: {hint, text?, beats?}
   The hidden word is never shown: only its measured length sets the bar, so the gap "fits" the word.
   The bar is drawn like a marker over the line, a slow sheen crosses it, and the hint sits under a
   hairline with an arrow that leans forward once. */
SKINS.sc_redaction = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.32);
  const hidden = S.text != null ? String(S.text).trim() : "";
  const hint = String(S.hint == null ? "" : S.hint).trim().toUpperCase();
  const W = 560, pad = 32, inner = W - pad * 2, barH = 72;
  const barW = Math.round(Math.min(inner, Math.max(200, hidden ? UI.measure(hidden, 64, UI.F.bold) + 32 : inner * 0.7)));
  const hSize = hint ? UI.fitSize(hint, inner - 40, 21, 15, UI.F.bold, 0.14) : 0;
  const hFits = UI.measure(hint, hSize, UI.F.bold, 0.14) <= inner - 40;
  const hLines = !hint ? [] : hFits ? [hint] : (() => {
    const out = []; let cur = "";
    for (const wd of hint.split(/\s+/)) { const nx = cur ? cur + " " + wd : wd; if (cur && UI.measure(nx, hSize, UI.F.bold, 0.14) > inner - 40) { out.push(cur); cur = wd; } else cur = nx; }
    if (cur) out.push(cur); return out.slice(0, 2);
  })();
  const hLh = Math.round(hSize * 1.35);
  const H = pad + barH + (hLines.length ? 28 + 1 + 22 + hLines.length * hLh : 0) + pad - 4;

  /* the card hugs its content and sits at the outer edge of the design box */
  const hintW = hLines.length ? 40 + Math.max(...hLines.map((l) => UI.measure(l, hSize, UI.F.bold, 0.14))) : 0;
  const pw = Math.round(Math.min(W, Math.max(380, Math.max(barW, hintW) + pad * 2 + 8)));
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, P.side === "left" ? 0 : W - pw, 0, pw, H, { bg: "rgba(34,36,41,.88)" });
  /* the line: a faint baseline of the hidden text, then the bar over it */
  const lineY = pad;
  const base = UI.hairline(card, pad, lineY + barH - 8, barW, { color: T.line2 });
  const bar = UI.el({ left: pad + "px", top: lineY + "px", width: barW + "px", height: barH + "px", borderRadius: "4px", overflow: "hidden",
    background: "repeating-linear-gradient(135deg, rgba(255,255,255,.028) 0 2px, rgba(255,255,255,0) 2px 9px), linear-gradient(180deg, #0E0F12 0%, #050506 100%)", boxShadow: "inset 0 1px 0 rgba(255,255,255,.07), 0 6px 18px rgba(0,0,0,.35)" }, card);
  const sheen = UI.el({ left: "-160px", top: "0px", width: "140px", height: barH + "px",
    background: "linear-gradient(100deg, rgba(255,255,255,0) 0%, rgba(255,255,255,.12) 50%, rgba(255,255,255,0) 100%)" }, bar);

  let rule = null, arrow = null, hEls = [];
  if (hLines.length) {
    const ry = lineY + barH + 28;
    rule = UI.hairline(card, pad, ry, pw - pad * 2);
    const hy = ry + 22;
    arrow = UI.icon(card, "arrow", pad, hy + (hLh - 24) / 2 - 1, 24, T.accent, 2.4);
    hEls = hLines.map((s, i) => UI.text(card, s, { left: (pad + 40) + "px", top: (hy + i * hLh) + "px", fontSize: hSize + "px",
      lineHeight: hLh + "px", letterSpacing: "0.14em", color: T.ink }));
  }

  /* choreography: card rises, the bar is drawn over the line and is complete on the word */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.55 });
  const drawAt = Math.max(t.inAt + 0.08, t.imp - 0.5);
  tl.fromTo(base, { scaleX: 0 }, { scaleX: 1, duration: 0.4, ease: "power3.out", immediateRender: false }, t.inAt + 0.05);
  tl.set(base, { scaleX: 0 }, 0);
  UI.enter(tl, bar, drawAt, "mask", { d: 0.5, ease: "power3.inOut" });
  if (rule) { tl.fromTo(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, t.imp - 0.1); tl.set(rule, { scaleX: 0 }, 0); }
  const hintAt = UI.beats(1, t.imp, t.exitAt - 0.6)[0];
  if (arrow) UI.enter(tl, arrow, hintAt, "slide", { d: 0.5, dx: -12 });
  hEls.forEach((e, i) => UI.enter(tl, e, hintAt + 0.06 + i * 0.06, "mask", { d: 0.5 }));
  if (arrow && t.exitAt - hintAt > 1.4) {
    tl.to(arrow, { x: 5, duration: 0.5, ease: "power2.inOut" }, hintAt + 0.8);
    tl.to(arrow, { x: 0, duration: 0.6, ease: "power2.inOut" }, hintAt + 1.3);
  }
  if (t.exitAt - t.imp > 0.8) tl.fromTo(sheen, { x: 0 }, { x: barW + 180, duration: Math.min(1.6, t.exitAt - t.imp), ease: "power1.inOut", immediateRender: false }, t.imp + 0.1);
  UI.drift(tl, G, t.imp + 0.6, t.exitAt);
  UI.leave(tl, card);
};
