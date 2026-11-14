/* sc_title: a full-screen chapter title, set like an editorial opener. Spec:
   {title, sub?, eyebrow?, beats?}
   Deep ground, the title broken into balanced lines (largest size that fits in <= 3 lines),
   each line rising out of its own mask on the beat, an accent rule under the eyebrow, the sub
   line last.  The whole scene dollies in slowly (1.00 -> 1.04) and a soft light drifts behind. */
SKINS.sc_title = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.4);
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };   // from-state holds until the tween starts
  /* balanced greedy wrap: lines of s at size within maxW */
  const wrap = (s, size, fam, maxW, track) => {
    const words = String(s || "").split(/\s+/).filter(Boolean), lines = [];
    let cur = "";
    for (const w of words) {
      const nx = cur ? cur + " " + w : w;
      if (cur && UI.measure(nx, size, fam, track) > maxW) { lines.push(cur); cur = w; } else cur = nx;
    }
    if (cur) lines.push(cur);
    return lines;
  };
  /* largest size at which s needs <= maxLines lines; then rebalance to even widths */
  const setType = (s, maxW, max, min, maxLines, fam, track) => {
    let size = max, lines = wrap(s, size, fam, maxW, track);
    while (size > min && (lines.length > maxLines || lines.some((l) => UI.measure(l, size, fam, track) > maxW))) { size -= 2; lines = wrap(s, size, fam, maxW, track); }
    if (lines.length > 1) {                       // balance: shrink the measure while the count holds
      let w = maxW;
      for (let k = 0; k < 24; k++) { const nw = w * 0.96, nl = wrap(s, size, fam, nw, track); if (nl.length > lines.length) break; w = nw; lines = nl; }
    }
    return { size, lines };
  };

  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 50%" }, root);

  /* light: a soft warm glow and a cool counter-light, both drifting slowly */
  const glow = UI.el({ left: "980px", top: "-260px", width: "1300px", height: "1000px", borderRadius: "50%",
    background: "radial-gradient(closest-side, rgba(255,255,255,.07), transparent 70%)", opacity: 0 }, cam);
  const glow2 = UI.el({ left: "-300px", top: "520px", width: "1100px", height: "800px", borderRadius: "50%",
    background: "radial-gradient(closest-side, rgba(140,170,255,.10), transparent 70%)", opacity: 0 }, cam);

  const X = 168, maxW = 1920 - X * 2;
  const title = String(S.title || "");
  const ty = setType(title, maxW, 168, 64, 3, UI.F.black, -0.01);
  const lh = Math.round(ty.size * 1.02);
  const eyebrow = S.eyebrow ? String(S.eyebrow) : "";
  const sub = S.sub ? String(S.sub) : "";
  const subT = sub ? setType(sub, Math.min(1240, maxW), 40, 26, 2, UI.F.regular, 0) : null;
  const eyeH = eyebrow ? 64 : 0, subH = subT ? 36 + subT.lines.length * Math.round(subT.size * 1.35) : 0;
  const blockH = eyeH + ty.lines.length * lh + subH;
  let y = Math.round((1080 - blockH) / 2 - 12);

  /* eyebrow: accent rule + tracked label */
  let rule = null, eye = null;
  if (eyebrow) {
    rule = UI.el({ left: X + "px", top: (y + 13) + "px", width: "56px", height: "4px", borderRadius: "2px", background: T.accent, transformOrigin: "0 50%" }, cam);
    eye = UI.label(cam, eyebrow, X + 80, y, { size: 24, color: T.ink2 });
    y += eyeH;
  }
  /* title lines, each in its own mask so it rises out of a clean edge */
  const lineEls = ty.lines.map((s, i) => {
    const m = UI.el({ left: (X - 8) + "px", top: (y + i * lh - ty.size * 0.12) + "px", width: (maxW + 16) + "px", height: Math.round(ty.size * 1.3) + "px", overflow: "hidden" }, cam);
    const tx = UI.text(m, s, { left: "8px", top: Math.round(ty.size * 0.12) + "px", fontFamily: UI.F.black, fontSize: ty.size + "px", lineHeight: lh + "px",
      letterSpacing: "-0.01em", color: T.ink, textShadow: "0 10px 40px rgba(0,0,0,.45)" });
    return { m, tx };
  });
  y += ty.lines.length * lh;
  let subEl = null;
  if (subT) {
    subEl = UI.el({ left: X + "px", top: (y + 28) + "px", width: maxW + "px" }, cam);
    subT.lines.forEach((s, i) => UI.text(subEl, s, { left: "0px", top: i * Math.round(subT.size * 1.35) + "px", fontFamily: UI.F.regular, fontSize: subT.size + "px", color: T.ink2 }));
  }
  /* depth: the longest word as a huge ghost behind everything, drifting slower (parallax) */
  const words = title.split(/\s+/).filter(Boolean), longest = words.reduce((a, w) => (w.length > a.length ? w : a), "");
  const gSize = UI.fitSize(longest, 1720, 340, 120, UI.F.black, -0.02);
  const ghost = UI.text(root, longest, { left: "100px", width: "1720px", textAlign: "right", top: (1080 - gSize * 0.78) + "px", fontFamily: UI.F.black, fontSize: gSize + "px",
    lineHeight: gSize + "px", color: "rgba(255,255,255,.03)", letterSpacing: "-0.02em", opacity: 0 });
  root.insertBefore(ghost, cam);
  /* choreography */
  const n = ty.lines.length;
  const first = Math.max(t.inAt + 0.1, t.imp - 0.35);
  const b = (S.beats && S.beats.length) ? UI.beats(n, first, t.exitAt - 1.0) : ty.lines.map((_, i) => first + i * 0.12);
  FT(cam, { scale: 1 }, { scale: 1.04, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  FT(glow, { opacity: 0, x: 0 }, { opacity: 1, x: -140, duration: t.d - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  FT(glow2, { opacity: 0, x: 0 }, { opacity: 1, x: 120, duration: t.d - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  FT(ghost, { opacity: 0, x: 60 }, { opacity: 1, x: -40, duration: t.exitAt - t.inAt, ease: "sine.out", immediateRender: false }, t.inAt);
  tl.to(ghost, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt);
  if (rule) { FT(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, t.inAt + 0.05); UI.enter(tl, eye, t.inAt + 0.12, "mask", { d: 0.6 }); }
  lineEls.forEach((L, i) => {
    FT(L.tx, { yPercent: 105 }, { yPercent: 0, duration: 0.75, ease: "expo.out", immediateRender: false }, b[i]);
    tl.set(L.tx, { yPercent: 105 }, 0);
  });
  if (subEl) UI.enter(tl, subEl, b[n - 1] + 0.3, "rise", { d: 0.6, dy: 14 });

  /* exit: lines drop back into their masks, the rest fades */
  lineEls.forEach((L, i) => tl.to(L.tx, { yPercent: -105, duration: t.ex, ease: "power2.in" }, t.exitAt + i * 0.03 - 0.06));
  [rule, eye, subEl].filter(Boolean).forEach((e) => tl.to(e, { opacity: 0, duration: t.ex * 0.9, ease: "power2.in" }, t.exitAt));
};
