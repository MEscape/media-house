/* sc_social_post: a generic social post (invented, neutral light UI, no platform look).
   Spec: {name, text, handle?, time?, likes?, comments?, shares?, beats?}
   The post slides in from the outer edge, header and text follow; on the beat the reactions land:
   the heart fills and the counts settle.  Long text wraps to five lines with an ellipsis; missing
   counts drop their reaction. */
SKINS.sc_social_post = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.3);
  const name = String(S.name == null ? "" : S.name).trim();
  const body = String(S.text == null ? "" : S.text).trim();
  const handle = S.handle != null && String(S.handle).trim() ? "@" + String(S.handle).trim().replace(/^@/, "") : "";
  const when = S.time != null ? String(S.time).trim() : "";
  const right = P.side !== "left";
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
  const ico = (parent, d, x, y, size, color, fill) => {
    const sv = K.svgBox(size, size, parent, { left: x + "px", top: y + "px" });
    const p = K.svg("path", { d, fill: fill || "none", stroke: color, "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round",
      transform: `scale(${size / 24})`, "vector-effect": "non-scaling-stroke" }, sv.svg);
    return { box: sv.box, path: p };
  };
  const HEART = "M12 20s-7.5-4.6-7.5-10.1A4.3 4.3 0 0 1 12 7.4a4.3 4.3 0 0 1 7.5 2.5C19.5 15.4 12 20 12 20z";
  const BUBBLE = "M4.5 5h15v10.5h-9l-4.5 4v-4h-1.5z";
  const SHARE = "M4.5 13v6.5h15V13M12 3.5v11M7.5 8 12 3.5 16.5 8";

  const W = 560, pad = 28, av = 56;
  const tSize = body.length > 140 ? 23 : 26, tLh = Math.round(tSize * 1.38);
  const lines = wrap(body, tSize, UI.F.regular, W - pad * 2, 5);
  const counts = [["likes", HEART], ["comments", BUBBLE], ["shares", SHARE]]
    .filter(([k]) => S[k] != null && String(S[k]).trim() !== "").map(([k, d]) => ({ k, d, v: UI.parse(S[k]) || { num: 0, dec: 0, grouped: true } }));
  const headH = av, textY = pad + headH + 20, textH = lines.length * tLh;
  const H = textY + textH + (counts.length ? 20 + 1 + 60 : pad);
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H, { r: T.r.xl, bg: L.card, line: "rgba(21,23,28,.06)" });

  /* header: initials tile (the one accent), name, handle · time, a neutral menu */
  const ini = name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => Array.from(w)[0].toUpperCase()).join("") || "•";
  const tile = UI.el({ left: pad + "px", top: pad + "px", width: av + "px", height: av + "px", borderRadius: "50%", background: T.accent }, card);
  UI.text(tile, ini, { left: "0px", top: "0px", width: av + "px", lineHeight: av + "px", textAlign: "center", fontSize: "22px", color: "#111" });
  const hx = pad + av + 16, hw = W - hx - pad - 40;
  const nSize = UI.fitSize(name, hw, 24, 18, UI.F.bold);
  const meta = [handle, when].filter(Boolean).join("  ·  ");
  const head = UI.el({ left: "0px", top: "0px", width: W + "px", height: (pad + av) + "px" }, card);
  UI.text(head, wrap(name, nSize, UI.F.bold, hw, 1)[0], { left: hx + "px", top: (pad + (meta ? 2 : 14)) + "px", fontSize: nSize + "px", color: L.ink });
  if (meta) UI.text(head, wrap(meta, 19, UI.F.regular, hw, 1)[0], { left: hx + "px", top: (pad + 31) + "px", fontSize: "19px", fontFamily: UI.F.regular, color: L.ink2 });
  [0, 1, 2].forEach((i) => UI.el({ left: (W - pad - 22 + i * 8) + "px", top: (pad + 14) + "px", width: "5px", height: "5px", borderRadius: "50%", background: L.ink3 }, head));
  const tEls = lines.map((s, i) => UI.text(card, s, { left: pad + "px", top: (textY + i * tLh) + "px", fontSize: tSize + "px", lineHeight: tLh + "px",
    fontFamily: UI.F.regular, color: L.ink }));

  /* reactions row */
  let heart = null, ring = null;
  const rows = [];
  if (counts.length) {
    const ry = textY + textH + 20;
    UI.el({ left: pad + "px", top: ry + "px", width: (W - pad * 2) + "px", height: "1px", background: L.line }, card);
    const colW = (W - pad * 2) / 3;
    counts.forEach((c, i) => {
      const g = UI.el({ left: (pad + i * colW) + "px", top: (ry + 17) + "px", width: colW + "px", height: "30px" }, card);
      const ic = ico(g, c.d, 0, 1, 26, L.ink2);
      const n = UI.text(g, UI.fmt(c.v.num, c.v.dec, true), { left: "36px", top: "0px", fontSize: "21px", lineHeight: "30px", fontFamily: UI.F.bold,
        color: L.ink2, fontVariantNumeric: "tabular-nums" });
      if (c.k === "likes") {
        heart = ic.path;
        ring = UI.el({ left: "-9px", top: "-8px", width: "44px", height: "44px", borderRadius: "50%", boxSizing: "border-box", border: `2px solid ${L.ink}`, opacity: 0 }, g);
      }
      rows.push({ g, n, c });
    });
  }

  /* choreography: slides in from the outer edge; text lines rise 60 ms apart; reactions on the beat */
  const dx = right ? 80 : -80;
  tl.fromTo(card, { opacity: 0, x: dx }, { opacity: 1, x: 0, duration: 0.6, ease: "expo.out", immediateRender: false }, t.inAt);
  tl.set(card, { opacity: 0 }, 0);
  UI.enter(tl, head, t.inAt + 0.1, "rise", { d: 0.5, dy: 8 });
  tEls.forEach((e, i) => UI.enter(tl, e, t.inAt + 0.18 + i * 0.06, "rise", { d: 0.5, dy: 10 }));
  const hit = UI.beats(1, Math.max(t.inAt + 0.6, t.imp + 0.2), t.exitAt - 0.6)[0];
  rows.forEach((r, i) => {
    UI.enter(tl, r.g, t.inAt + 0.3 + i * 0.07, "rise", { d: 0.45, dy: 6 });
    const v = r.c.v.num;
    if (v >= 10) UI.roll(tl, r.n, Math.round(v * 0.92), v, hit + i * 0.08, 0.8, { dec: r.c.v.dec, grouped: true });
  });
  if (heart) {
    tl.fromTo(heart, { attr: { fill: "rgba(21,23,28,0)" } }, { attr: { fill: L.ink }, duration: 0.25, ease: "power2.out", immediateRender: false }, hit);
    tl.to(heart, { attr: { stroke: L.ink }, duration: 0.25 }, hit);
    tl.fromTo(ring, { opacity: 0.7, scale: 0.6 }, { opacity: 0, scale: 1.3, duration: 0.55, ease: "expo.out", immediateRender: false }, hit);
    tl.to(rows[0].n, { color: L.ink, duration: 0.25 }, hit);
  }
  UI.drift(tl, G, hit + 0.4, t.exitAt);
  tl.to(card, { opacity: 0, x: dx * 0.4, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
