/* sc_extrude_text: a flagship title with depth, done in 2D: the heavy face sits on a stacked
   extrusion (graded from the ink to the ground), a soft cast shadow, and one light glint that
   sweeps across the face.  Spec: {text, sub?, eyebrow?, beats?}
   text: the exact words (1-2 lines, fitted); sub: one quiet line under it; beats: [when the
   title is said] -> the depth has grown and the glint passes then.  Full-screen on the deep
   ground; the block rises, the extrusion grows out of the face, the scene pushes in slowly. */
SKINS.sc_extrude_text = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.4);
  const FT = (el, a, b, at) => { tl.fromTo(el, a, Object.assign({ immediateRender: false }, b), at); tl.set(el, a, 0); };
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
    while (size > min && !fits(lines, size, maxW)) { size -= 2; lines = wrap(s, size, fam, maxW, tr); }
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

  const text = clean(S.text), sub = clean(S.sub), eyebrow = clean(S.eyebrow);
  const fam = UI.F.black, tr = -0.01, maxW = 1480;
  /* 1-2 lines large; a long title keeps every word in up to 3 smaller lines */
  let ty = setType(text, maxW, 220, 72, 2, fam, tr);
  if (ty.lines[ty.lines.length - 1].endsWith("…") && !text.endsWith("…")) ty = setType(text, maxW, 120, 52, 3, fam, tr);
  const size = ty.size, lh = Math.round(size * 1.04), D = Math.min(24, Math.max(8, Math.round(size * 0.1)));
  const subT = sub ? setType(sub, 1200, 40, 26, 2, UI.F.regular, 0) : null;
  const eyeH = eyebrow ? 64 : 0, subH = subT ? 40 + subT.lines.length * Math.round(subT.size * 1.35) : 0;
  const blockH = eyeH + ty.lines.length * lh + D + subH;
  const mix = (p) => `color-mix(in srgb, ${T.ink} ${p}%, ${T.surfaceSolid})`;
  const depth = (k) => {
    const out = [];
    for (let i = 1; i <= k; i++) out.push(`${(i * 0.55).toFixed(2)}px ${i}px 0 ${mix(Math.round(40 - 28 * (i / D)))}`);
    out.push(`0 ${k + 16}px 36px rgba(0,0,0,.55)`);
    return out.join(", ");
  };

  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 50%" }, root);
  let y = Math.round((1080 - blockH) / 2);
  let rule = null, eye = null;
  if (eyebrow) {
    const ew = UI.measure(eyebrow.toUpperCase(), 24, UI.F.bold, 0.14) + 80;
    rule = UI.el({ left: ((1920 - ew) / 2) + "px", top: (y + 13) + "px", width: "56px", height: "4px", borderRadius: "2px", background: T.accent, transformOrigin: "0 50%" }, cam);
    eye = UI.label(cam, eyebrow, (1920 - ew) / 2 + 80, y, { size: 24, color: T.ink2 });
    y += eyeH;
  }
  const block = UI.el({ left: "0px", top: y + "px", width: "1920px", height: (ty.lines.length * lh + D) + "px", transformOrigin: "50% 60%" }, cam);
  const faces = [], glints = [];
  ty.lines.forEach((l, i) => {
    const css = { left: "0px", top: (i * lh) + "px", width: "1920px", textAlign: "center", fontFamily: fam, fontSize: size + "px", lineHeight: lh + "px", letterSpacing: tr + "em" };
    faces.push(UI.text(block, l, Object.assign({}, css, { color: mix(93), textShadow: depth(0) })));
    const g = UI.text(block, l, Object.assign({}, css, { color: "transparent", backgroundImage: "linear-gradient(100deg, rgba(255,255,255,0) 42%, rgba(255,255,255,.95) 50%, rgba(255,255,255,0) 58%)",
      backgroundSize: "300% 100%", backgroundPosition: "100% 0", backgroundRepeat: "no-repeat" }));
    g.style.webkitBackgroundClip = "text"; g.style.backgroundClip = "text";
    glints.push(g);
  });
  y += ty.lines.length * lh + D;
  let subEl = null;
  if (subT) {
    subEl = UI.el({ left: "0px", top: (y + 32) + "px", width: "1920px" }, cam);
    subT.lines.forEach((s, i) => UI.text(subEl, s, { left: "0px", width: "1920px", textAlign: "center", top: i * Math.round(subT.size * 1.35) + "px",
      fontFamily: UI.F.regular, fontSize: subT.size + "px", color: T.ink2 }));
  }

  /* choreography: rise, depth grows out of the face, glint on the beat */
  const b = (S.beats || []).map(Number).filter((x) => isFinite(x));
  const hit = Math.min(Math.max(b.length ? b[0] : t.imp + 0.3, t.inAt + 0.7), t.exitAt - 0.9);
  FT(cam, { scale: 1 }, { scale: 1.04, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut" }, t.inAt);
  FT(block, { opacity: 0, y: 40, scale: 0.96 }, { opacity: 1, y: 0, scale: 1, duration: 0.8, ease: "expo.out" }, t.inAt + 0.05);
  const dp = { k: 0 };
  const setDepth = () => faces.forEach((f) => { f.style.textShadow = depth(Math.round(dp.k)); });
  tl.fromTo(dp, { k: 0 }, { k: D, duration: Math.max(0.5, hit - t.inAt - 0.1), ease: "expo.out", immediateRender: false, onUpdate: setDepth }, t.inAt + 0.15);
  glints.forEach((g) => FT(g, { backgroundPosition: "100% 0" }, { backgroundPosition: "0% 0", duration: 0.9, ease: "power2.inOut" }, hit));
  if (rule) { FT(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out" }, t.inAt + 0.05); UI.enter(tl, eye, t.inAt + 0.12, "mask", { d: 0.6 }); }
  if (subEl) UI.enter(tl, subEl, Math.min(hit, t.inAt + 0.6), "rise", { d: 0.6, dy: 14 });
  tl.to(block, { opacity: 0, y: -16, duration: t.ex, ease: "power2.in" }, t.exitAt);
  [rule, eye, subEl].filter(Boolean).forEach((e) => tl.to(e, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt));
};
