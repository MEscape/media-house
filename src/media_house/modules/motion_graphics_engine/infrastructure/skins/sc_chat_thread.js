/* sc_chat_thread: a generic messenger thread (invented neutral UI). Spec:
   {messages: [{text, me?}], title?, beats?}
   Each message lands on its beat; an incoming one is announced by typing dots just before.
   Incoming bubbles are white, own ("me") bubbles carry the accent.  When the thread is taller than
   the room, older messages scroll up.  Long messages wrap to four lines with an ellipsis. */
SKINS.sc_chat_thread = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.3);
  const msgs = (Array.isArray(S.messages) ? S.messages : []).map((m) => (m && typeof m === "object" ? m : { text: m }))
    .map((m) => ({ text: String(m.text == null ? "" : m.text).trim(), me: !!m.me })).filter((m) => m.text);
  const title = S.title != null ? String(S.title).trim() : "";
  const wrap = (s, size, fam, w, max) => {
    const out = []; let cur = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = cur ? cur + " " + wd : wd;
      if (cur && UI.measure(nx, size, fam) > w) { out.push(cur); cur = wd; } else cur = nx;
    }
    if (cur) out.push(cur);
    const cut = out.length > max; out.length = Math.min(out.length, max);
    return out.map((l, i) => { let x = l + (cut && i === out.length - 1 ? "…" : "");
      while (x.length > 1 && UI.measure(x, size, fam) > w) x = x.slice(0, -2) + "…"; return x; });
  };

  const W = 560, pad = 24, gap = 12, fs = 24, lh = 33, bPadX = 20, bPadY = 13, maxBW = 400;
  const headH = title ? 76 : 0, maxH = 700;
  /* lay out every bubble in thread coordinates */
  let y = pad;
  const lay = msgs.map((m) => {
    const ls = wrap(m.text, fs, UI.F.regular, maxBW - bPadX * 2, 4);
    const bw = Math.ceil(Math.max(...ls.map((l) => UI.measure(l, fs, UI.F.regular)))) + bPadX * 2 + 2;
    const bh = ls.length * lh + bPadY * 2;
    const o = { m, ls, bw: Math.max(64, bw), bh, y };
    y += bh + gap;
    return o;
  });
  const typingH = 52, contentH = y - gap + pad + typingH * 0;
  const viewH = Math.min(maxH - headH, Math.max(contentH, 160));
  const H = headH + viewH;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H, { r: T.r.xl, bg: L.bg, line: "rgba(21,23,28,.06)", clip: true });
  if (title) {
    const hd = UI.el({ left: "0px", top: "0px", width: W + "px", height: headH + "px", background: L.card }, card);
    UI.el({ left: "0px", top: (headH - 1) + "px", width: W + "px", height: "1px", background: L.line }, hd);
    const ini = title.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => Array.from(w)[0].toUpperCase()).join("");
    const a = UI.el({ left: pad + "px", top: "16px", width: "44px", height: "44px", borderRadius: "50%", background: L.bg }, hd);
    UI.text(a, ini, { left: "0px", top: "0px", width: "44px", lineHeight: "44px", textAlign: "center", fontSize: "18px", color: L.ink2 });
    const tw = W - pad * 2 - 60, ts = UI.fitSize(title, tw, 24, 18, UI.F.bold);
    UI.text(hd, wrap(title, ts, UI.F.bold, tw, 1)[0], { left: (pad + 60) + "px", top: "0px", lineHeight: headH + "px", fontSize: ts + "px", color: L.ink });
  }
  const view = UI.el({ left: "0px", top: headH + "px", width: W + "px", height: viewH + "px", overflow: "hidden" }, card);
  const thread = UI.el({ left: "0px", top: "0px", width: W + "px", height: contentH + "px" }, view);
  const bubbles = lay.map((o) => {
    const x = o.m.me ? W - pad - o.bw : pad;
    const b = UI.el({ left: x + "px", top: o.y + "px", width: o.bw + "px", height: o.bh + "px", borderRadius: "22px", boxSizing: "border-box",
      background: o.m.me ? T.accent : L.card, boxShadow: o.m.me ? "none" : "0 2px 8px rgba(21,23,28,.06)",
      transformOrigin: o.m.me ? "100% 100%" : "0 100%" }, thread);
    if (o.m.me) b.style.borderBottomRightRadius = "8px"; else b.style.borderBottomLeftRadius = "8px";
    o.ls.forEach((l, i) => UI.text(b, l, { left: bPadX + "px", top: (bPadY + i * lh) + "px", lineHeight: lh + "px", fontSize: fs + "px",
      fontFamily: UI.F.regular, color: o.m.me ? "#111" : L.ink }));
    return b;
  });
  /* older messages fade out under the top edge as the thread scrolls */
  if (contentH > viewH) UI.el({ left: "0px", top: "0px", width: W + "px", height: "40px", background: `linear-gradient(${L.bg}, rgba(244,245,247,0))` }, view);
  /* typing indicator (reused): three dots in a small white bubble */
  const typ = UI.el({ left: pad + "px", top: "0px", width: "84px", height: "48px", borderRadius: "22px", background: L.card, opacity: 0,
    boxShadow: "0 2px 8px rgba(21,23,28,.06)" }, thread);
  typ.style.borderBottomLeftRadius = "8px";
  const dots = [0, 1, 2].map((i) => UI.el({ left: (22 + i * 16) + "px", top: "20px", width: "9px", height: "9px", borderRadius: "50%", background: L.ink3 }, typ));

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6, dy: 18 });
  const first = t.inAt + 0.45;
  const bt = UI.beats(lay.length, first, t.exitAt - 0.7);
  for (let i = 1; i < bt.length; i++) bt[i] = Math.max(bt[i], bt[i - 1] + 0.3);
  const scrollFor = (bottom) => Math.min(0, viewH - pad - bottom);
  let shift = 0;
  lay.forEach((o, i) => {
    const at = bt[i];
    if (!o.m.me) {
      const tAt = Math.max(i ? bt[i - 1] + 0.2 : t.inAt + 0.15, at - 0.7);
      if (at - tAt >= 0.3) {
        const ns = scrollFor(o.y + 48);
        if (ns < shift) { tl.to(thread, { y: ns, duration: 0.35, ease: "power3.out" }, tAt); shift = ns; }
        tl.set(typ, { top: o.y + "px" }, tAt);
        tl.fromTo(typ, { opacity: 0, scale: 0.85 }, { opacity: 1, scale: 1, duration: 0.25, ease: "power3.out", immediateRender: false }, tAt);
        for (let k = 0, x = tAt + 0.1; x < at - 0.05; k++, x += 0.16) dots.forEach((d, j) => tl.set(d, { opacity: (k % 3) === j ? 1 : 0.4 }, x));
        tl.set(typ, { opacity: 0 }, at);
      }
    }
    const ns = scrollFor(o.y + o.bh);
    if (ns < shift) { tl.to(thread, { y: ns, duration: 0.45, ease: "power3.out" }, at - 0.05); shift = ns; }
    tl.fromTo(bubbles[i], { opacity: 0, scale: 0.88, y: 10 }, { opacity: 1, scale: 1, y: 0, duration: 0.45, ease: "expo.out", immediateRender: false }, at);
    tl.set(bubbles[i], { opacity: 0 }, 0);
  });
  tl.set(typ, { opacity: 0 }, 0); tl.set(thread, { y: 0 }, 0);
  UI.leave(tl, card);
};
