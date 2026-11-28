/* sc_stack_headline: an oversized headline that fills the frame in two or three heavy lines.
   Spec: {text, eyebrow?, accent?, beats?}
   text: the exact words (best 2-8 words); each line is set as wide as the frame allows, so the
   stack reads as one block.  The split into lines is chosen to keep the line sizes close.
   accent: a word of text (or its 0-based index) set in the accent.  beats: per line.
   Lines rise out of their masks, the block pushes in slowly, lines leave upward. */
SKINS.sc_stack_headline = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.4);
  const FT = (el, a, b, at) => { tl.fromTo(el, a, Object.assign({ immediateRender: false }, b), at); tl.set(el, a, 0); };
  const text = (S.text == null ? "" : String(S.text)).trim().replace(/\s+/g, " ");
  const eyebrow = S.eyebrow ? String(S.eyebrow).trim() : "";
  const words = text.split(" ").filter(Boolean);
  const X = 120, maxW = 1920 - X * 2, fam = UI.F.black, tr = -0.02, cap = 300, lead = 0.9;
  const eyeH = eyebrow ? 64 : 0, maxH = 1080 - 220 - eyeH;
  /* size of a line that fills maxW (width scales linearly with size) */
  const fill = (s) => Math.min(cap, Math.floor(maxW / Math.max(1, UI.measure(s, 100, fam, tr)) * 100));
  /* every split into 1..3 lines; best = largest smallest line after fitting the height, sizes close */
  const splits = [[words]];
  for (let a = 1; a < words.length; a++) {
    splits.push([words.slice(0, a), words.slice(a)]);
    for (let b = a + 1; b < words.length; b++) splits.push([words.slice(0, a), words.slice(a, b), words.slice(b)]);
  }
  let best = null;
  for (const sp of splits) {
    const lines = sp.map((w) => w.join(" "));
    let sizes = lines.map(fill);
    const h = sizes.reduce((x, s) => x + s * lead, 0);
    if (h > maxH) sizes = sizes.map((s) => Math.floor(s * maxH / h));
    const lo = Math.min(...sizes), hi = Math.max(...sizes);
    const score = lo * (lines.length === 1 && words.length > 1 ? 0.8 : 1) - 0.35 * (hi - lo);
    if (!best || score > best.score) best = { lines, sizes, score };
  }
  const lines = best.lines, sizes = best.sizes.map((s) => Math.max(40, s));
  /* accent word */
  const norm = (s) => String(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
  let accentIdx = -1;
  if (typeof S.accent === "number") accentIdx = S.accent;
  else if (S.accent != null && String(S.accent).trim()) { const want = norm(S.accent); accentIdx = words.findIndex((w) => norm(w) === want); }

  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 50%" }, root);
  const blockH = eyeH + sizes.reduce((x, s) => x + Math.round(s * lead), 0);
  let y = Math.round((1080 - blockH) / 2);
  let rule = null, eye = null;
  if (eyebrow) {
    rule = UI.el({ left: X + "px", top: (y + 13) + "px", width: "56px", height: "4px", borderRadius: "2px", background: T.accent, transformOrigin: "0 50%" }, cam);
    eye = UI.label(cam, eyebrow, X + 80, y, { size: 24, color: T.ink2 });
    y += eyeH;
  }
  let wi = 0;
  const lineEls = lines.map((s, i) => {
    const size = sizes[i], lh = Math.round(size * lead);
    const m = UI.el({ left: (X - 12) + "px", top: (y - Math.round(size * 0.14)) + "px", width: (maxW + 40) + "px", height: Math.round(lh + size * 0.3) + "px", overflow: "hidden" }, cam);
    const tx = UI.el({ left: "12px", top: Math.round(size * 0.14) + "px", whiteSpace: "nowrap", fontFamily: fam, fontSize: size + "px", lineHeight: lh + "px",
      letterSpacing: tr + "em", color: T.ink, textShadow: "0 10px 40px rgba(0,0,0,.45)" }, m);
    s.split(" ").forEach((w, k) => {
      const span = document.createElement("span");
      span.textContent = (k ? " " : "") + w;
      if (wi === accentIdx) span.style.color = T.accent;
      tx.appendChild(span); wi++;
    });
    y += lh;
    return tx;
  });

  /* choreography */
  const n = lineEls.length, first = Math.max(t.inAt + 0.1, t.imp - 0.3);
  const at = (S.beats && S.beats.length) ? UI.beats(n, first, t.exitAt - 0.9) : lineEls.map((_, i) => first + i * 0.11);
  FT(cam, { scale: 1 }, { scale: 1.035, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut" }, t.inAt);
  if (rule) { FT(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out" }, t.inAt + 0.05); UI.enter(tl, eye, t.inAt + 0.12, "mask", { d: 0.6 }); }
  lineEls.forEach((e, i) => FT(e, { yPercent: 160 }, { yPercent: 0, duration: 0.75, ease: "expo.out" }, at[i]));
  lineEls.forEach((e, i) => tl.to(e, { yPercent: -160, duration: t.ex, ease: "power2.in" }, t.exitAt - 0.1 + i * 0.03));
  [rule, eye].filter(Boolean).forEach((e) => tl.to(e, { opacity: 0, duration: t.ex * 0.9, ease: "power2.in" }, t.exitAt));
};
