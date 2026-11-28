/* sc_glitch_text: a punchline that cuts in with a short, controlled channel split, then holds
   clean.  Spec: {text, label?, beats?}
   text: the exact words (1-2 lines, fitted); beats: [when the punchline lands].
   The tear lasts ~0.3 s (four hard steps: slices shift, a red and a light ghost split sideways,
   seeded so every render is identical), then the type sits still; one 2-step echo on exit.
   Planners skip this part when the brief forbids glitch effects. */
SKINS.sc_glitch_text = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.28);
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
    const fits = (ls, sz) => ls.length <= maxLines && ls.every((l) => UI.measure(l, sz, fam, tr) <= maxW);
    let size = max, lines = wrap(s, size, fam, maxW, tr);
    while (size > min && !fits(lines, size)) { size -= 1; lines = wrap(s, size, fam, maxW, tr); }
    if (!fits(lines, size)) {
      const clip = (l) => { if (UI.measure(l, size, fam, tr) <= maxW) return l; while (l.length > 1 && UI.measure(l + "…", size, fam, tr) > maxW) l = l.slice(0, -1).trimEnd(); return l + "…"; };
      lines = [...lines.slice(0, maxLines - 1), lines.slice(maxLines - 1).join(" ")].map(clip);
    } else if (lines.length > 1) {   // balance: shrink the measure while the line count holds
      let w = maxW;
      for (let k = 0; k < 20; k++) { const nw = w * 0.96, nl = wrap(s, size, fam, nw, tr); if (nl.length > lines.length || nl.some((l) => UI.measure(l, size, fam, tr) > nw)) break; w = nw; lines = nl; }
    }
    return { size, lines };
  };

  const text = clean(S.text), label = clean(S.label).toUpperCase();
  const W = 1690, H = 238, X = 32, maxW = 1480, fam = UI.F.black;
  const labH = label ? 38 : 0;
  const ty = setType(text, maxW, 96, 40, 2, fam, -0.015);
  let size = ty.size, lh = Math.round(size * 1.1);
  if (labH + ty.lines.length * lh > H - 16) { size = Math.floor((H - 16 - labH) / ty.lines.length / 1.1); lh = Math.round(size * 1.1); }
  const blockH = labH + ty.lines.length * lh, top0 = H - blockH - 8;
  const R = UI.room(W, H, "left", "bottom"), G = R.g;
  const lineW = Math.max(...ty.lines.map((l) => UI.measure(l, size, fam, -0.015)), label ? UI.measure(label, 20, UI.F.bold, 0.14) + 40 : 0);
  const field = UI.el({ left: "-80px", top: (top0 - 50) + "px", width: (lineW + 300) + "px", height: (blockH + 110) + "px",
    background: "radial-gradient(closest-side, rgba(0,0,0,.45), rgba(0,0,0,.2) 60%, rgba(0,0,0,0))" }, G);
  let lab = null, bar = null;
  if (label) {
    bar = UI.el({ left: X + "px", top: (top0 + 9) + "px", width: "28px", height: "3px", background: T.accent, transformOrigin: "0 50%" }, G);
    lab = UI.label(G, label, X + 40, top0, { size: 20, color: T.ink });
  }
  /* three copies of the type block: red ghost, light ghost, the clean face on top */
  const block = (color, op, shadow) => {
    const b = UI.el({ left: X + "px", top: (top0 + labH) + "px", width: (maxW + 40) + "px", height: (ty.lines.length * lh + size * 0.3) + "px", opacity: 0 }, G);
    ty.lines.forEach((l, i) => UI.text(b, l, { left: "0px", top: (i * lh) + "px", fontFamily: fam, fontSize: size + "px", lineHeight: lh + "px",
      letterSpacing: "-0.015em", color, opacity: op, textShadow: shadow || "none" }));
    return b;
  };
  const ghostR = block(T.red, 0.9), ghostL = block(T.ink, 0.45), face = block(T.ink, 1, "0 2px 20px rgba(0,0,0,.45), 0 1px 3px rgba(0,0,0,.35)");
  ghostR.style.mixBlendMode = "screen"; ghostL.style.mixBlendMode = "screen";

  /* the tear: hard steps (tl.set), seeded offsets, slice clip bands */
  const rnd = K.rng((P.seed || 7) * 31 + 5);
  const sl = () => { const a = Math.round(rnd() * 55), b = Math.round(rnd() * (90 - a)); return `inset(${a}% 0 ${Math.max(0, 100 - a - 12 - b)}% 0)`; };
  const tear = (at, steps, amp) => {
    for (let k = 0; k < steps; k++) {
      const s = at + k * 0.07, f = 1 - k / steps;
      tl.set(face, { opacity: 1, x: Math.round((rnd() - 0.5) * 2 * amp * 0.5 * f), clipPath: k % 2 ? "inset(0% 0 0% 0)" : sl() }, s);
      tl.set(ghostR, { opacity: 1, x: Math.round(-amp * f - rnd() * 6), clipPath: sl() }, s);
      tl.set(ghostL, { opacity: 1, x: Math.round(amp * f + rnd() * 6), clipPath: sl() }, s);
    }
    const end = at + steps * 0.07;
    tl.set(face, { x: 0, clipPath: "inset(0% 0 0% 0)" }, end);
    tl.set([ghostR, ghostL], { opacity: 0, x: 0 }, end);
    return end;
  };
  const b = (S.beats || []).map(Number).filter((x) => isFinite(x));
  const hit = Math.min(Math.max(b.length ? b[0] - 0.1 : t.imp - 0.12, t.inAt + 0.05), t.exitAt - 0.8);
  tl.set([face, ghostR, ghostL], { opacity: 0 }, 0);
  tl.fromTo(field, { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power2.out", immediateRender: false }, Math.max(0, hit - 0.15));
  tl.set(field, { opacity: 0 }, 0);
  if (lab) {
    tl.fromTo(bar, { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, Math.max(0, hit - 0.12));
    tl.set(bar, { scaleX: 0 }, 0);
    UI.enter(tl, lab, Math.max(0, hit - 0.06), "mask", { d: 0.5 });
  }
  const settled = tear(hit, 4, 14);
  UI.drift(tl, G, settled + 0.2, t.exitAt);
  /* exit: a 2-step echo, then the type is cut away */
  tear(t.exitAt - 0.02, 2, 9);
  tl.set(face, { opacity: 0 }, t.exitAt + 0.13);
  [field, bar, lab].filter(Boolean).forEach((e) => tl.to(e, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt));
};
