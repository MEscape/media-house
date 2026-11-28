/* sc_typewriter: a line typed letter by letter, low in the frame. Spec: {text, label?, beats?}
   text: the exact words (1-3 lines, fitted); label: a small tracked eyebrow.
   beats: [start, end] local seconds of the typing (else it starts as the part enters and runs at
   ~22 characters per second, finished well before the exit).  An accent caret leads the typing
   and blinks during the hold.  No box: a soft shadow field keeps the type legible. */
SKINS.sc_typewriter = (P, K, tl) => {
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
    const fits = (ls, sz) => ls.length <= maxLines && ls.every((l) => UI.measure(l, sz, fam, tr) <= maxW);
    let size = max, lines = wrap(s, size, fam, maxW, tr);
    while (size > min && !fits(lines, size)) { size -= 1; lines = wrap(s, size, fam, maxW, tr); }
    if (!fits(lines, size)) {
      const clip = (l) => { if (UI.measure(l, size, fam, tr) <= maxW) return l; while (l.length > 1 && UI.measure(l + "…", size, fam, tr) > maxW) l = l.slice(0, -1).trimEnd(); return l + "…"; };
      lines = [...lines.slice(0, maxLines - 1), lines.slice(maxLines - 1).join(" ")].map(clip);
    }
    return { size, lines };
  };

  const text = clean(S.text), label = clean(S.label).toUpperCase();
  const W = 1690, H = 238, X = 32, maxW = 1480;
  const labH = label ? 38 : 0;
  const ty = setType(text, maxW, 64, 30, 3, UI.F.bold, 0);
  let size = ty.size, lh = Math.round(size * 1.18);
  if (labH + ty.lines.length * lh > H - 16) { size = Math.floor((H - 16 - labH) / ty.lines.length / 1.18); lh = Math.round(size * 1.18); }
  const lines = ty.lines, blockH = labH + lines.length * lh, top0 = H - blockH - 8;
  const R = UI.room(W, H, "left", "bottom"), G = R.g;
  const maxLineW = Math.max(...lines.map((l) => UI.measure(l, size, UI.F.bold)), label ? UI.measure(label, 20, UI.F.bold, 0.14) + 40 : 0);
  const field = UI.el({ left: "-80px", top: (top0 - 50) + "px", width: (maxLineW + 300) + "px", height: (blockH + 110) + "px",
    background: "radial-gradient(closest-side, rgba(0,0,0,.42), rgba(0,0,0,.18) 60%, rgba(0,0,0,0))" }, G);
  const shadow = "0 2px 20px rgba(0,0,0,.45), 0 1px 3px rgba(0,0,0,.35)";
  let lab = null, bar = null;
  if (label) {
    bar = UI.el({ left: X + "px", top: (top0 + 9) + "px", width: "28px", height: "3px", background: T.accent, transformOrigin: "0 50%" }, G);
    lab = UI.label(G, label, X + 40, top0, { size: 20, color: T.ink });
    lab.style.textShadow = shadow;
  }
  const els = lines.map((_, i) => UI.text(G, "", { left: X + "px", top: (top0 + labH + i * lh) + "px", fontSize: size + "px", lineHeight: lh + "px", textShadow: shadow }));
  const caret = UI.el({ left: X + "px", top: (top0 + labH + size * 0.16) + "px", width: Math.max(3, Math.round(size * 0.07)) + "px", height: Math.round(size * 0.92) + "px",
    background: T.accent, borderRadius: "2px", opacity: 0 }, G);

  /* typing: one tween over all characters; each update sets the lines and moves the caret */
  const chars = lines.map((l) => Array.from(l)), total = chars.reduce((a, c) => a + c.length, 0);
  const b = (S.beats || []).map(Number).filter((x) => isFinite(x));
  const t0 = Math.min(Math.max(b.length ? b[0] : t.inAt + 0.2, t.inAt + 0.1), t.exitAt - 0.8);
  const t1 = Math.min(Math.max(b.length > 1 ? b[1] : t0 + total / 22, t0 + 0.3), t.exitAt - 0.5);
  const show = (k) => {
    let left = Math.round(k), li = 0;
    els.forEach((e, i) => { const n = Math.min(left, chars[i].length); e.textContent = chars[i].slice(0, n).join(""); if (left > 0) li = i; left -= n; });
    const typed = els[li].textContent;
    caret.style.left = (X + UI.measure(typed, size, UI.F.bold) + (typed ? size * 0.06 : 0)) + "px";
    caret.style.top = (top0 + labH + li * lh + size * 0.16) + "px";
  };
  const st = { k: 0 };
  show(0);
  tl.fromTo(st, { k: 0 }, { k: total, duration: t1 - t0, ease: "none", immediateRender: false, onUpdate: () => show(st.k) }, t0);
  tl.set(st, { k: 0, onComplete: () => show(0) }, 0);
  /* caret: steady while typing, blinks before and after */
  tl.set(caret, { opacity: 0 }, 0);
  for (let s = t.inAt; s < t0; s += 0.5) { tl.set(caret, { opacity: 1 }, s); tl.set(caret, { opacity: 0 }, Math.min(s + 0.25, t0)); }
  tl.set(caret, { opacity: 1 }, t0);
  for (let s = t1 + 0.3; s < t.exitAt; s += 0.53) { tl.set(caret, { opacity: 0 }, s); tl.set(caret, { opacity: 1 }, Math.min(s + 0.26, t.exitAt)); }

  tl.fromTo(field, { opacity: 0 }, { opacity: 1, duration: 0.4, ease: "power2.out", immediateRender: false }, t.inAt);
  tl.set(field, { opacity: 0 }, 0);
  if (lab) {
    tl.fromTo(bar, { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, t.inAt);
    tl.set(bar, { scaleX: 0 }, 0);
    UI.enter(tl, lab, t.inAt + 0.06, "mask", { d: 0.5 });
  }
  UI.drift(tl, G, t1, t.exitAt);
  tl.to(G, { opacity: 0, y: -10, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
