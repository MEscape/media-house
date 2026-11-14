/* sc_toast: a product-UI notification. Spec: {text, sub?, icon?, beats?}
   icon: one of the kit's drawn icons (cart, check, truck, lock, calendar, bolt, home, globe, info,
   plus, arrow, search, clock); default check.  The toast slides in from the outer edge (side),
   the icon tile acknowledges once (a hairline ring), a quiet timer line runs out during the hold. */
SKINS.sc_toast = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const text = String(S.text == null ? "" : S.text).trim();
  const sub = S.sub != null ? String(S.sub).trim() : "";
  const icon = S.icon ? String(S.icon).trim().toLowerCase() : "check";
  const W = 560, ip = 22, IS = 60, tx = ip + IS + 20, rp = 28, maxTxt = W - tx - rp;
  const right = P.side !== "left";

  const wrap = (s, size, fam, w) => {
    const out = []; let cur = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = cur ? cur + " " + wd : wd;
      if (cur && UI.measure(nx, size, fam) > w) { out.push(cur); cur = wd; } else cur = nx;
    }
    if (cur) out.push(cur);
    return out.length ? out : [""];
  };
  const tSize = UI.fitSize(text, maxTxt, 30, 24, UI.F.bold);
  const tLines = UI.measure(text, tSize, UI.F.bold) > maxTxt ? wrap(text, tSize, UI.F.bold, maxTxt).slice(0, 2) : [text];
  const sSize = sub ? UI.fitSize(sub, maxTxt, 22, 18, UI.F.regular) : 0;
  const sLines = sub ? (UI.measure(sub, sSize, UI.F.regular) > maxTxt ? wrap(sub, sSize, UI.F.regular, maxTxt).slice(0, 2) : [sub]) : [];
  const tLh = Math.round(tSize * 1.2), sLh = Math.round(sSize * 1.35);
  const txtH = tLines.length * tLh + (sLines.length ? 4 + sLines.length * sLh : 0);
  const txtW = Math.max(...tLines.map((l) => UI.measure(l, tSize, UI.F.bold)), ...sLines.map((l) => UI.measure(l, sSize, UI.F.regular)), 0);
  const w = Math.round(Math.min(W, Math.max(380, tx + txtW + rp + 8)));
  const h = Math.round(Math.max(IS + ip * 2, txtH + 48));

  const R = UI.room(W, h), G = R.g;
  const x0 = right ? W - w : 0;
  const toast = UI.panel(G, x0, 0, w, h, { r: T.r.xl, bg: "rgba(24,25,29,.92)", clip: true });
  /* icon tile in the accent, drawn icon in ink-dark */
  const iy = (h - IS) / 2;
  const tile = UI.el({ left: ip + "px", top: iy + "px", width: IS + "px", height: IS + "px", borderRadius: T.r.lg + "px", background: T.accent }, toast);
  UI.icon(tile, icon, (IS - 32) / 2, (IS - 32) / 2, 32, "#111", 2.2);
  const ring = UI.el({ left: (x0 + ip) + "px", top: iy + "px", width: IS + "px", height: IS + "px", boxSizing: "border-box",
    borderRadius: T.r.lg + "px", border: `2px solid ${T.accent}`, opacity: 0 }, G);
  const ty = (h - txtH) / 2;
  const tEls = tLines.map((s, i) => UI.text(toast, s, { left: tx + "px", top: (ty + i * tLh) + "px", fontSize: tSize + "px", lineHeight: tLh + "px" }));
  const sy = ty + tLines.length * tLh + 4;
  const sEls = sLines.map((s, i) => UI.text(toast, s, { left: tx + "px", top: (sy + i * sLh) + "px", fontSize: sSize + "px", lineHeight: sLh + "px",
    fontFamily: UI.F.regular, color: T.ink2, fontVariantNumeric: "tabular-nums" }));
  /* (inside the 1 px border: the padding box is h - 2 high) */
  const timer = UI.el({ left: "0px", top: (h - 2 - 3) + "px", width: (w - 2) + "px", height: "3px", background: "rgba(255,255,255,.26)",
    transformOrigin: right ? "0 50%" : "100% 50%" }, toast);

  /* choreography: slides in from the outer edge, lands on the word; contents follow 60 ms apart */
  const dx = right ? 90 : -90;
  tl.fromTo(toast, { opacity: 0, x: dx }, { opacity: 1, x: 0, duration: 0.6, ease: "expo.out", immediateRender: false }, t.inAt);
  tl.set(toast, { opacity: 0 }, 0);
  tl.fromTo(tile, { scale: 0.7, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.5, ease: "back.out(1.3)", immediateRender: false }, t.inAt + 0.12);
  tl.set(tile, { opacity: 0 }, 0);
  [...tEls, ...sEls].forEach((e, i) => UI.enter(tl, e, t.inAt + 0.14 + i * 0.06, "rise", { d: 0.5, dy: 10 }));
  const ack = UI.beats(1, Math.max(t.inAt + 0.4, t.imp), t.exitAt - 0.5)[0];
  tl.fromTo(ring, { opacity: 0.8, scale: 1 }, { opacity: 0, scale: 1.32, duration: 0.6, ease: "expo.out", immediateRender: false }, ack);
  tl.fromTo(timer, { scaleX: 1 }, { scaleX: 0, duration: Math.max(0.2, t.exitAt - ack), ease: "none", immediateRender: false }, ack);
  tl.to(toast, { opacity: 0, x: dx * 0.5, duration: t.ex, ease: "power2.in" }, t.exitAt);
  tl.to(ring, { opacity: 0, duration: 0.01 }, t.exitAt);
};
