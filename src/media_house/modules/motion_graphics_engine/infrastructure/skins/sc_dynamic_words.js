/* sc_dynamic_words: a phrase built word by word where the layout itself moves: each new word
   takes its place and the words already set glide to keep the block centred (kinetic layout).
   Spec: {text, eyebrow?, accent?, beats?}
   text: the exact words (best 2-10, set in up to 3 balanced lines); beats: one per word (when it
   is spoken), else an even cadence landing the last word on the impact; accent: a word (or its
   0-based index) set in the accent.  Full-screen on the deep ground. */
SKINS.sc_dynamic_words = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.4);
  const FT = (el, a, b, at) => { tl.fromTo(el, a, Object.assign({ immediateRender: false }, b), at); tl.set(el, a, 0); };
  const text = (S.text == null ? "" : String(S.text)).trim().replace(/\s+/g, " ");
  const words = text.split(" ").filter(Boolean);
  const fam = UI.F.black, tr = -0.015, maxW = 1560, eyebrow = S.eyebrow ? String(S.eyebrow).trim() : "";
  /* lines: largest size where the words need <= 3 lines, balanced */
  const lay = (size, w) => {
    const out = []; let cur = [];
    for (const wd of words) { const nx = cur.concat(wd); if (cur.length && UI.measure(nx.join(" "), size, fam, tr) > w) { out.push(cur); cur = [wd]; } else cur = nx; }
    if (cur.length) out.push(cur);
    return out;
  };
  let size = 150, lines = lay(size, maxW);
  const ok = (ls, sz, w) => ls.length <= 3 && ls.every((l) => UI.measure(l.join(" "), sz, fam, tr) <= w);
  while (size > 48 && !ok(lines, size, maxW)) { size -= 2; lines = lay(size, maxW); }
  if (lines.length > 1) { let w = maxW; for (let k = 0; k < 20; k++) { const nw = w * 0.96, nl = lay(size, nw); if (nl.length > lines.length || !ok(nl, size, nw)) break; w = nw; lines = nl; } }
  const lh = Math.round(size * 1.08), sp = UI.measure(" ", size, fam, tr);
  const ww = words.map((w) => UI.measure(w, size, fam, tr));
  const lineOf = []; lines.forEach((l, li) => l.forEach(() => lineOf.push(li)));
  const eyeH = eyebrow ? 70 : 0;
  /* positions of words 0..k-1 when only k words are set: each line centred, block centred */
  const layout = (k) => {
    const shown = lines.map((l, li) => l.filter((_, j) => lineOf.indexOf(li) + j < k)).filter((l) => l.length);
    const nL = shown.length, top = Math.round((1080 - nL * lh) / 2 + eyeH / 2);
    const pos = []; let idx = 0;
    shown.forEach((l, li) => {
      const lw = l.reduce((a, _, j) => a + ww[idx + j], 0) + sp * (l.length - 1);
      let x = (1920 - lw) / 2;
      l.forEach((_, j) => { pos.push({ x, y: top + li * lh }); x += ww[idx + j] + sp; });
      idx += l.length;
    });
    return pos;
  };
  const norm = (s) => String(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
  let accentIdx = -1;
  if (typeof S.accent === "number") accentIdx = S.accent;
  else if (S.accent != null && String(S.accent).trim()) { const want = norm(S.accent); accentIdx = words.findIndex((w) => norm(w) === want); }

  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 50%" }, root);
  const fin = layout(words.length);
  let rule = null, eye = null;
  if (eyebrow) {
    const ew = UI.measure(eyebrow.toUpperCase(), 24, UI.F.bold, 0.14) + 80, ey = fin[0].y - eyeH;
    rule = UI.el({ left: ((1920 - ew) / 2) + "px", top: (ey + 13) + "px", width: "56px", height: "4px", borderRadius: "2px", background: T.accent, transformOrigin: "0 50%" }, cam);
    eye = UI.label(cam, eyebrow, (1920 - ew) / 2 + 80, ey, { size: 24, color: T.ink2 });
  }
  const els = words.map((w, i) => UI.text(cam, w, { left: "0px", top: "0px", fontFamily: fam, fontSize: size + "px", lineHeight: lh + "px", letterSpacing: tr + "em",
    color: i === accentIdx ? T.accent : T.ink, textShadow: "0 10px 40px rgba(0,0,0,.45)" }));

  /* timing: beats per word or a cadence that lands the last word on the impact */
  const n = words.length, given = (S.beats || []).map(Number).filter((x) => isFinite(x));
  const cad = Math.min(0.32, Math.max(0.14, (t.exitAt - 1.2 - t.inAt) / Math.max(1, n)));
  const at = words.map((_, i) => (i < given.length ? Math.min(Math.max(given[i] - 0.15, t.inAt + 0.05), t.exitAt - 0.9) : Math.max(t.inAt + 0.05, t.imp - 0.3) + cad * i));
  for (let i = 1; i < n; i++) at[i] = Math.max(at[i], at[i - 1] + 0.08);
  /* every word: appears at its slot of layout(i+1), then glides with each later arrival */
  els.forEach((e, i) => {
    const p0 = layout(i + 1)[i];
    tl.set(e, { x: p0.x, y: p0.y, opacity: 0 }, 0);
    tl.fromTo(e, { opacity: 0, scale: 0.96, x: p0.x, y: p0.y + 26 }, { opacity: 1, scale: 1, y: p0.y, duration: 0.55, ease: "expo.out", immediateRender: false }, at[i]);
    for (let k = i + 1; k < n; k++) {
      const p = layout(k + 1)[i];
      tl.to(e, { x: p.x, y: p.y, duration: 0.6, ease: "expo.out", overwrite: false }, at[k]);
    }
  });
  FT(cam, { scale: 1 }, { scale: 1.03, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut" }, t.inAt);
  if (rule) { FT(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out" }, t.inAt + 0.05); UI.enter(tl, eye, t.inAt + 0.12, "mask", { d: 0.6 }); }
  els.forEach((e, i) => tl.to(e, { opacity: 0, y: "-=14", duration: t.ex, ease: "power2.in" }, t.exitAt - 0.1 + i * Math.min(0.012, 0.1 / n)));
  [rule, eye].filter(Boolean).forEach((e) => tl.to(e, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt));
};
