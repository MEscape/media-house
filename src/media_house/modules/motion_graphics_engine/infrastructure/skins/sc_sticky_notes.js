/* sc_sticky_notes: short notes stuck beside the speaker. Spec:
   {notes: ["..", ..], title?, beats?}
   Square paper notes (the first in the accent colour, the rest white paper) with an adhesive
   band, a lifted lower corner and a soft shadow, each at a small fixed tilt.  Each note is
   pressed on at its beat (a short settle, no bounce).  1 note: one large note; up to 6 notes in
   two columns.  Text sets in up to four measured lines, smaller when long, ellipsized past that. */
SKINS.sc_sticky_notes = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const notes = (Array.isArray(S.notes) ? S.notes : []).map((s) => String(s == null ? "" : s).trim()).filter(Boolean).slice(0, 6);
  const n = Math.max(1, notes.length);
  const wrap = (s, size, fam, maxW) => {
    const words = s.split(/\s+/).filter(Boolean), out = []; let cur = "";
    for (const w of words) { const nx = cur ? cur + " " + w : w; if (cur && UI.measure(nx, size, fam) > maxW) { out.push(cur); cur = w; } else cur = nx; }
    if (cur) out.push(cur); return out;
  };
  const setType = (s, maxW, maxH, max, min) => {
    for (let size = max; size >= min; size--) {
      const lh = Math.round(size * 1.2), ls = wrap(s, size, UI.F.bold, maxW);
      if (ls.length * lh <= maxH && ls.every((l) => UI.measure(l, size, UI.F.bold) <= maxW)) return { size, lh, lines: ls };
    }
    const size = min, lh = Math.round(size * 1.2), cap = Math.max(1, Math.floor(maxH / lh));
    let ls = wrap(s, size, UI.F.bold, maxW);
    if (ls.length > cap) { ls = ls.slice(0, cap); let x = ls[cap - 1]; while (x.length > 1 && UI.measure(x + "…", size, UI.F.bold) > maxW) x = x.slice(0, -1); ls[cap - 1] = x.trimEnd() + "…"; }
    ls = ls.map((l) => { let x = l; while (x.length > 1 && UI.measure(x, size, UI.F.bold) > maxW) x = x.slice(0, -1); return x; });
    return { size, lh, lines: ls };
  };
  const cols = n === 1 ? 1 : 2, rows = Math.ceil(n / cols);
  const NW = n === 1 ? 440 : 272, NH = n === 1 ? 400 : (rows >= 3 ? 196 : 236), gap = 28;
  const titleH = S.title ? 56 : 0;
  const W = cols * NW + (cols - 1) * gap + 24, H = titleH + rows * NH + (rows - 1) * gap + 24;
  const R = UI.room(W, H), G = R.g;
  let title = null;
  if (S.title) {
    const tt = String(S.title).trim().toUpperCase(), ts = UI.fitSize(tt, W - 52, 22, 14, UI.F.bold, 0.14);
    const tw = Math.min(W - 12, Math.ceil(UI.measure(tt, ts, UI.F.bold, 0.14)) + 66);
    const plate = UI.panel(G, 12, 0, tw, 40, { r: 20 });
    UI.el({ left: "18px", top: "18px", width: "20px", height: "3px", background: T.accent }, plate);
    UI.label(plate, tt, 48, (40 - ts * 1.15) / 2 - 1, { size: ts, color: T.ink, w: tw - 60 });
    title = [plate];
  }
  const tilts = [-2.2, 1.8, 1.2, -1.6, -1, 2];
  const els = notes.map((s, i) => {
    const c = i % cols, r = Math.floor(i / cols);
    /* odd rows nudge sideways so the grid does not read as a table */
    const x = 12 + c * (NW + gap) + (r % 2 ? 6 : -6) * (cols > 1 ? 1 : 0), y = titleH + 12 + r * (NH + gap);
    const bg = i === 0 ? T.accent : L.card;
    const note = UI.el({ left: x + "px", top: y + "px", width: NW + "px", height: NH + "px", background: bg, borderRadius: "3px",
      boxShadow: "0 16px 26px -10px rgba(0,0,0,.55), 0 3px 6px rgba(0,0,0,.25)", transformOrigin: "50% 0%" }, G);
    /* adhesive band (a hair darker) and a lifted lower-right corner */
    UI.el({ left: "0px", top: "0px", width: NW + "px", height: Math.round(NH * 0.16) + "px", background: "rgba(0,0,0,.045)", borderRadius: "3px 3px 0 0" }, note);
    UI.el({ left: "0px", top: "0px", width: NW + "px", height: NH + "px", borderRadius: "3px",
      background: "linear-gradient(135deg, rgba(255,255,255,0) 70%, rgba(0,0,0,.07) 100%)" }, note);
    const padX = n === 1 ? 36 : 24, top = Math.round(NH * 0.16) + 10;
    const ty = setType(s, NW - padX * 2, NH - top - 18, n === 1 ? 52 : 34, n === 1 ? 26 : 17);
    const blockH = ty.lines.length * ty.lh, y0 = top + Math.max(0, (NH - top - 14 - blockH) / 2);
    ty.lines.forEach((l, k) => UI.text(note, l, { left: padX + "px", top: (y0 + k * ty.lh) + "px", fontSize: ty.size + "px", lineHeight: ty.lh + "px",
      color: L.ink, letterSpacing: "-0.005em" }));
    return { note, tilt: tilts[i % tilts.length] };
  });

  /* choreography: each note pressed on at its beat */
  if (title) title.forEach((e, i) => UI.enter(tl, e, t.inAt + i * 0.06, i ? "mask" : "rise", { d: 0.5, dy: 8 }));
  const at = UI.beats(els.length, t.inAt + 0.1, t.exitAt - 0.7);
  if (!(S.beats || []).length) els.forEach((_, i) => { at[i] = t.inAt + 0.1 + i * 0.22; });
  els.forEach((e, i) => {
    tl.set(e.note, { opacity: 0, rotation: e.tilt }, 0);
    tl.fromTo(e.note, { opacity: 0, scale: 1.07, y: -10, rotation: e.tilt * 2.2 }, { opacity: 1, scale: 1, y: 0, rotation: e.tilt, duration: 0.42, ease: "expo.out", immediateRender: false }, at[i]);
    const f0 = at[i] + 0.5;
    if (t.exitAt - f0 > 0.8) tl.to(e.note, { y: -3, duration: t.exitAt - f0, ease: "sine.inOut" }, f0);
    UI.leave(tl, e.note, { at: t.exitAt + Math.min(i, 4) * 0.02 });
  });
  if (title) title.forEach((e) => UI.leave(tl, e));
};
