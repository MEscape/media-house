/* sc_quote_card: a pulled sentence, set large on a plain card beside the speaker. Spec:
   {text, by?, role?, beats?}
   text: the exact words quoted (set in German quotes „…“); by/role: who said it, where.
   A large accent quote mark, the sentence in balanced lines (largest size that fits in <= 4
   lines) rising out of their masks (on spec.beats per line when given), then the attribution
   under a short accent rule. */
SKINS.sc_quote_card = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const clean = (v) => (v == null ? "" : String(v)).trim().replace(/\s+/g, " ");
  const wrap = (s, size, fam, maxW, tr) => {
    const out = []; let cur = "";
    for (const w of s.split(" ").filter(Boolean)) {
      const nx = cur ? cur + " " + w : w;
      if (cur && UI.measure(nx, size, fam, tr) > maxW) { out.push(cur); cur = w; } else cur = nx;
    }
    if (cur) out.push(cur);
    return out;
  };
  /* largest size <= max at which s needs <= maxLines lines, then balanced; at min the tail is ellipsised */
  const setType = (s, maxW, max, min, maxLines, fam, tr) => {
    const fits = (ls, sz, w) => ls.length <= maxLines && ls.every((l) => UI.measure(l, sz, fam, tr) <= w);
    let size = max, lines = wrap(s, size, fam, maxW, tr);
    while (size > min && !fits(lines, size, maxW)) { size -= 1; lines = wrap(s, size, fam, maxW, tr); }
    if (!fits(lines, size, maxW)) {
      const clip = (l) => { if (UI.measure(l, size, fam, tr) <= maxW) return l; while (l.length > 1 && UI.measure(l + "…", size, fam, tr) > maxW) l = l.slice(0, -1).trimEnd(); return l + "…"; };
      return { size, lines: [...lines.slice(0, maxLines - 1), lines.slice(maxLines - 1).join(" ")].map(clip) };
    }
    if (lines.length > 1) {
      let w = maxW;
      for (let k = 0; k < 20; k++) { const nw = w * 0.96, nl = wrap(s, size, fam, nw, tr); if (nl.length > lines.length || !fits(nl, size, nw)) break; w = nw; lines = nl; }
    }
    return { size, lines };
  };

  const body = clean(S.text).replace(/^[„“"»«']+|[“”"»«']+$/g, "");
  const by = clean(S.by), role = clean(S.role);
  const W = 560, pad = 40, inner = W - pad * 2;
  /* up to 4 lines at a comfortable size; a long quote keeps every word in up to 9 smaller lines */
  let q = setType("„" + body + "“", inner, 46, 30, 4, UI.F.bold, -0.01);
  if (q.lines[q.lines.length - 1].endsWith("…") && !body.endsWith("…")) q = setType("„" + body + "“", inner, 34, 20, 9, UI.F.bold, -0.01);
  const lh = Math.round(q.size * 1.24);
  const markH = 64, attrH = by || role ? 30 + (by ? 30 : 0) + (role ? 26 : 0) : 0;
  const H = Math.round(pad + markH + q.lines.length * lh + attrH + pad - 4);
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H, { r: T.r.lg });

  /* the quote mark: a drawn glyph in the accent, set large but quiet */
  const mark = UI.text(card, "“", { left: (pad - 4) + "px", top: (pad - 22) + "px", fontFamily: UI.F.black, fontSize: "132px", lineHeight: "132px", color: T.accent });
  let y = pad + markH;
  const lines = q.lines.map((l, i) => {
    const m = UI.el({ left: pad + "px", top: (y + i * lh - Math.round(q.size * 0.1)) + "px", width: (inner + 12) + "px", height: Math.ceil(lh + q.size * 0.3) + "px", overflow: "hidden" }, card);
    return UI.text(m, l, { left: "0px", top: Math.round(q.size * 0.1) + "px", fontSize: q.size + "px", lineHeight: lh + "px", letterSpacing: "-0.01em" });
  });
  y += q.lines.length * lh + 22;
  let rule = null, byEl = null, roleEl = null;
  if (by || role) {
    rule = UI.hairline(card, pad, y, 40, { h: 3, color: T.accent });
    y += 16;
    if (by) { byEl = UI.text(card, by, { left: pad + "px", top: y + "px", width: inner + "px", overflow: "hidden", textOverflow: "ellipsis", fontSize: UI.fitSize(by, inner, 22, 17, UI.F.bold) + "px", color: T.ink }); y += 30; }
    if (role) roleEl = UI.text(card, role, { left: pad + "px", top: y + "px", width: inner + "px", overflow: "hidden", textOverflow: "ellipsis", fontSize: UI.fitSize(role, inner, 18, 15, UI.F.regular) + "px", fontFamily: UI.F.regular, color: T.ink3 });
  }

  /* choreography: card rises, the mark settles, lines rise (beats per line), attribution last */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  tl.fromTo(mark, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.6, ease: "expo.out", immediateRender: false }, t.inAt + 0.1);
  tl.set(mark, { opacity: 0 }, 0);
  const first = Math.max(t.inAt + 0.16, t.imp - 0.3);
  const at = (S.beats && S.beats.length) ? UI.beats(lines.length, first, t.exitAt - 0.9) : lines.map((_, i) => first + i * 0.09);
  lines.forEach((e, i) => {
    tl.fromTo(e, { yPercent: 125 }, { yPercent: 0, duration: 0.65, ease: "expo.out", immediateRender: false }, at[i]);
    tl.set(e, { yPercent: 125 }, 0);
  });
  const last = at[at.length - 1] + 0.3;
  if (rule) { tl.fromTo(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, last); tl.set(rule, { scaleX: 0 }, 0); }
  [byEl, roleEl].filter(Boolean).forEach((e, i) => UI.enter(tl, e, last + 0.08 + i * 0.07, "rise", { d: 0.45, dy: 8 }));
  UI.drift(tl, G, last + 0.4, t.exitAt);
  UI.leave(tl, card);
};
