/* sc_keyword: a key line set in editorial type, low in the frame. Spec: {text, eyebrow?, accent?, beats?}
   Words rise one by one out of their own masks (on spec.beats when given, else a 90 ms cadence that
   lands the last word on the impact).  accent: a word of the line (or its 0-based index) set in the
   accent colour.  No box: a soft shadow field keeps the type legible on any picture. */
SKINS.sc_keyword = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const text = String(S.text == null ? "" : S.text).trim().replace(/\s+/g, " ");
  const eyebrow = S.eyebrow != null ? String(S.eyebrow).trim().toUpperCase() : "";
  const tall = P.h > P.w;  /* a Short: a narrow, taller line box so the words stack large */
  const W = tall ? 640 : 1690, H = tall ? 460 : 238, inner = W - 64;
  const R = UI.room(W, H, "left", "bottom"), G = R.g;

  /* size: one line as large as fits (<= 92), else two balanced lines (<= 78), else smaller */
  const words = text.split(" ").filter(Boolean);
  const eyeH = eyebrow ? 36 : 0, room2 = H - eyeH - 16;
  const big = tall ? 108 : 92;
  let size = UI.fitSize(text, inner, big, 40, UI.F.bold), lines = [words];
  if (size < 64 && words.length > 1) {
    let best = null;
    for (let k = 1; k < words.length; k++) {
      const a = words.slice(0, k).join(" "), b = words.slice(k).join(" ");
      const sz = Math.min(UI.fitSize(a, inner, tall ? 96 : 78, 36, UI.F.bold), UI.fitSize(b, inner, tall ? 96 : 78, 36, UI.F.bold), Math.floor(room2 / 2 / 1.12));
      if (!best || sz > best.sz) best = { sz, lines: [words.slice(0, k), words.slice(k)] };
    }
    if (best.sz > size) { size = best.sz; lines = best.lines; }
  }
  const lh = Math.round(size * 1.12), blockH = eyeH + lines.length * lh;
  const top0 = H - blockH - 8;
  const maxLineW = Math.max(...lines.map((l) => UI.measure(l.join(" "), size, UI.F.bold)), eyebrow ? UI.measure(eyebrow, 22, UI.F.bold, 0.16) + 40 : 0);

  /* accent word: by text (case/punctuation-insensitive) or by index */
  const norm = (s) => String(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
  let accentIdx = -1;
  if (typeof S.accent === "number") accentIdx = S.accent;
  else if (S.accent != null && String(S.accent).trim()) {
    const want = norm(S.accent); accentIdx = words.findIndex((w) => norm(w) === want);
  }

  /* soft legibility field behind the type (no box edge) */
  const field = UI.el({ left: "-80px", top: (top0 - 50) + "px", width: (maxLineW + 300) + "px", height: (blockH + 110) + "px",
    background: "radial-gradient(closest-side, rgba(0,0,0,.42), rgba(0,0,0,.18) 60%, rgba(0,0,0,0))" }, G);
  let eyeEls = [];
  if (eyebrow) {
    const bar = UI.el({ left: "32px", top: (top0 + 10) + "px", width: "28px", height: "3px", background: T.accent, transformOrigin: "0 50%" }, G);
    const lab = UI.text(G, eyebrow, { left: "72px", top: top0 + "px", fontSize: "22px", letterSpacing: "0.16em", color: T.ink, lineHeight: "24px",
      textShadow: "0 1px 12px rgba(0,0,0,.6), 0 1px 2px rgba(0,0,0,.4)" });
    eyeEls = [bar, lab];
  }
  const shadow = "0 2px 20px rgba(0,0,0,.45), 0 1px 3px rgba(0,0,0,.35)";
  const inners = [];
  let wi = 0;
  lines.forEach((ln, li) => {
    const row = UI.el({ left: "32px", top: (top0 + eyeH + li * lh) + "px", height: lh + "px", display: "flex", alignItems: "flex-end",
      whiteSpace: "nowrap", columnGap: (size * 0.26) + "px" }, G);
    row.style.position = "absolute";
    ln.forEach((w) => {
      const mask = document.createElement("span");
      Object.assign(mask.style, { display: "inline-block", overflow: "hidden", paddingBottom: (size * 0.12) + "px", marginBottom: (-size * 0.12) + "px" });
      const span = document.createElement("span");
      Object.assign(span.style, { display: "inline-block", fontFamily: UI.F.bold, fontSize: size + "px", lineHeight: lh + "px", letterSpacing: "-0.015em",
        color: wi === accentIdx ? T.accent : T.ink, textShadow: shadow });
      span.textContent = w;
      mask.appendChild(span); row.appendChild(mask); inners.push(span); wi++;
    });
  });

  /* timing: beats per word if given, else a cadence that lands the last word on the impact */
  const n = inners.length, given = (S.beats || []).map(Number).filter((x) => isFinite(x));
  const cad = Math.min(0.09, n > 1 ? 0.9 / (n - 1) : 0.09);
  const first = Math.max(0.02, t.imp - 0.32 - cad * (n - 1));
  const at = inners.map((_, i) => {
    if (i < given.length) return Math.min(Math.max(given[i] - 0.25, 0.02), t.exitAt - 0.7);
    const prev = i > 0 && i - 1 < given.length ? Math.min(Math.max(given[i - 1] - 0.25, 0.02), t.exitAt - 0.7) : null;
    return prev != null ? prev + cad : (given.length ? null : first + cad * i);
  });
  for (let i = 0; i < n; i++) if (at[i] == null) at[i] = at[i - 1] + cad;
  const firstAt = Math.min(...at);
  tl.fromTo(field, { opacity: 0 }, { opacity: 1, duration: 0.4, ease: "power2.out", immediateRender: false }, Math.max(0, firstAt - 0.15));
  tl.set(field, { opacity: 0 }, 0);
  if (eyeEls.length) {
    tl.fromTo(eyeEls[0], { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, Math.max(0, firstAt - 0.14));
    tl.set(eyeEls[0], { scaleX: 0 }, 0);
    UI.enter(tl, eyeEls[1], Math.max(0, firstAt - 0.08), "mask", { d: 0.5 });
  }
  inners.forEach((s, i) => {
    tl.fromTo(s, { yPercent: 110 }, { yPercent: 0, duration: 0.6, ease: "expo.out", immediateRender: false }, at[i]);
    tl.set(s, { yPercent: 110 }, 0);
  });
  UI.drift(tl, G, Math.max(...at) + 0.5, t.exitAt);
  /* exit: the words drop back into their masks, quickly staggered, the field fades */
  const st = Math.min(0.025, (t.ex * 0.5) / Math.max(1, n - 1));
  inners.forEach((s, i) => tl.to(s, { yPercent: -110, duration: t.ex - st * (n - 1) * 0.5, ease: "power2.in" }, t.exitAt - 0.06 + st * i * 0.5));
  eyeEls.forEach((e) => tl.to(e, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt - 0.06));
  tl.to(field, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt - 0.06);
};
