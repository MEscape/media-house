/* sc_overlay_text: the channel's on-screen text system: a short line (ideally 3-5 words, the
   speaker's exact words) whose look follows its job.  Spec: {text, job?, label?, beats?}
   job: "reinforce" (default: repeats what is said, centred, bold), "emphasis" (the key line,
   heavier, an accent rule lands under it), "info" (extra information the speech does not say:
   left, on a glass slab with an optional label chip), "reaction" (an aside / comment: right,
   lighter weight behind an accent tick).  Every line rises out of its own mask (slide-up mask
   reveal), on spec.beats per line when given. */
SKINS.sc_overlay_text = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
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

  const jobs = ["reinforce", "emphasis", "info", "reaction"];
  const job = jobs.includes(String(S.job || "").toLowerCase()) ? String(S.job).toLowerCase() : "reinforce";
  const text = clean(S.text), label = clean(S.label);
  const W = 1690, H = 238;
  const J = { reinforce: { fam: UI.F.bold, max: 76, min: 34, maxW: 1500, align: "center", color: T.ink },
    emphasis: { fam: UI.F.black, max: 92, min: 36, maxW: 1500, align: "center", color: T.ink },
    info: { fam: UI.F.regular, max: 44, min: 30, maxW: 1080, align: "left", color: T.ink },
    reaction: { fam: UI.F.regular, max: 52, min: 32, maxW: 980, align: "right", color: T.ink } }[job];
  const labH = job === "info" && label ? 48 : 0, ruleH = job === "emphasis" ? 22 : 0, slab = job === "info";
  const padX = slab ? 32 : 0, padY = slab ? 22 : 0;
  const ty = setType(text, J.maxW, J.max, J.min, 3, J.fam, job === "emphasis" ? -0.015 : -0.005);
  let size = ty.size, lh = Math.round(size * 1.16);
  const room = H - 16 - labH - ruleH - padY * 2;
  if (ty.lines.length * lh > room) { size = Math.floor(room / ty.lines.length / 1.16); lh = Math.round(size * 1.16); }
  const tr = job === "emphasis" ? -0.015 : -0.005;
  const widths = ty.lines.map((l) => UI.measure(l, size, J.fam, tr)), maxLineW = Math.max(...widths);
  const blockW = Math.max(maxLineW, labH ? 200 : 0) + padX * 2 + (job === "reaction" ? 28 : 0);
  const blockH = labH + ty.lines.length * lh + ruleH + padY * 2;
  const R = UI.room(W, H, "left", "bottom"), G = R.g;
  const bx = J.align === "left" ? 32 : J.align === "right" ? W - 32 - blockW : (W - blockW) / 2, by = H - blockH - 8;
  const shadow = slab ? "none" : "0 2px 20px rgba(0,0,0,.45), 0 1px 3px rgba(0,0,0,.35)";
  let field = null, box = null;
  if (slab) box = UI.panel(G, bx, by, blockW, blockH, { r: T.r.md, clip: true });
  else field = UI.el({ left: (bx - 150) + "px", top: (by - 50) + "px", width: (blockW + 300) + "px", height: (blockH + 110) + "px",
    background: "radial-gradient(closest-side, rgba(0,0,0,.42), rgba(0,0,0,.18) 60%, rgba(0,0,0,0))" }, G);
  const host = box || UI.el({ left: bx + "px", top: by + "px", width: blockW + "px", height: blockH + "px" }, G);
  let chipEl = null;
  if (labH) chipEl = UI.chip(host, label, padX, padY, { size: 17 });
  let tick = null;
  if (job === "reaction") tick = UI.el({ left: "0px", top: Math.round(lh * 0.18) + "px", width: "4px", height: (ty.lines.length * lh - Math.round(lh * 0.3)) + "px",
    borderRadius: "2px", background: T.accent, transformOrigin: "50% 0" }, host);
  const tx0 = padX + (job === "reaction" ? 28 : 0), innerW = blockW - tx0 - padX;
  const lines = ty.lines.map((l, i) => {
    const m = UI.el({ left: (tx0 - 10) + "px", top: (padY + labH + i * lh - Math.round(size * 0.12)) + "px", width: (innerW + 20) + "px", height: Math.ceil(lh + size * 0.32) + "px", overflow: "hidden" }, host);
    return UI.text(m, l, { left: "10px", top: Math.round(size * 0.12) + "px", width: innerW + "px", textAlign: J.align === "center" ? "center" : "left",
      fontFamily: J.fam, fontSize: size + "px", lineHeight: lh + "px", letterSpacing: tr + "em", color: J.color, textShadow: shadow });
  });
  let rule = null;
  if (ruleH) {
    const lastW = widths[widths.length - 1], rw = Math.min(lastW, Math.max(120, lastW * 0.4));
    rule = UI.el({ left: ((blockW - rw) / 2) + "px", top: (labH + ty.lines.length * lh + 6) + "px", width: rw + "px", height: "6px", borderRadius: "3px",
      background: T.accent, transformOrigin: "0 50%", boxShadow: "0 2px 12px rgba(0,0,0,.35)" }, host);
  }

  /* choreography */
  const first = Math.max(t.inAt + 0.1, t.imp - 0.35);
  const at = (S.beats && S.beats.length) ? UI.beats(lines.length, first, t.exitAt - 0.8) : lines.map((_, i) => first + i * 0.1);
  if (field) { tl.fromTo(field, { opacity: 0 }, { opacity: 1, duration: 0.4, ease: "power2.out", immediateRender: false }, Math.max(0, at[0] - 0.15)); tl.set(field, { opacity: 0 }, 0); }
  if (box) UI.enter(tl, box, Math.max(0, at[0] - 0.2), "mask", { d: 0.55 });
  if (chipEl) UI.enter(tl, chipEl, at[0] - 0.05, "rise", { d: 0.45, dy: 8 });
  if (tick) { tl.fromTo(tick, { scaleY: 0 }, { scaleY: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, Math.max(0, at[0] - 0.1)); tl.set(tick, { scaleY: 0 }, 0); }
  if (job === "reaction") { tl.fromTo(host, { x: 30 }, { x: 0, duration: 0.7, ease: "expo.out", immediateRender: false }, Math.max(0, at[0] - 0.1)); }
  lines.forEach((e, i) => {
    tl.fromTo(e, { yPercent: 125 }, { yPercent: 0, duration: 0.6, ease: "expo.out", immediateRender: false }, at[i]);
    tl.set(e, { yPercent: 125 }, 0);
  });
  if (rule) { tl.fromTo(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.55, ease: "expo.out", immediateRender: false }, at[at.length - 1] + 0.25); tl.set(rule, { scaleX: 0 }, 0); }
  UI.drift(tl, G, at[at.length - 1] + 0.5, t.exitAt);
  /* exit: lines drop back into their masks, the rest fades */
  lines.forEach((e, i) => tl.to(e, { yPercent: -125, duration: t.ex, ease: "power2.in" }, t.exitAt - 0.08 + i * 0.025));
  [field, box, chipEl, tick, rule].filter(Boolean).forEach((e) => tl.to(e, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt));
};
