/* sc_end_screen: an end-screen layout on the scene ground. Spec:
   {cards: [label, label?], title?, eyebrow?, subscribe?}
   Reserves the zones the platform's end-screen elements are placed on: one or two 16:9 video
   placeholders (glass frames, a play mark, the label as a chip) on the right, the headline and the
   subscribe area (a round channel slot with a slowly turning accent arc and the subscribe pill) on
   the left.  Generic: nothing of a real platform's UI.  Cards enter one after the other; a soft
   light passes over them during the hold.  Optional texts collapse, the stack re-centres. */
SKINS.sc_end_screen = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.4);
  const clip = (s, size, fam, w, track) => { s = String(s); if (UI.measure(s, size, fam, track) <= w) return s; while (s.length > 1 && UI.measure(s + "…", size, fam, track) > w) s = s.slice(0, -1); return s.trimEnd() + "…"; };
  const wrap = (s, size, fam, w) => {
    const out = []; let cur = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) { const nx = cur ? cur + " " + wd : wd; if (cur && UI.measure(nx, size, fam) > w) { out.push(cur); cur = wd; } else cur = nx; }
    if (cur) out.push(cur);
    return out;
  };
  const cards = (Array.isArray(S.cards) ? S.cards : [S.cards]).filter((c) => c != null && String(c).trim() !== "").slice(0, 2).map((c) => String(c).trim());
  const title = S.title ? String(S.title).trim() : "", eyebrow = S.eyebrow ? String(S.eyebrow).trim() : "";
  const subscribe = S.subscribe ? String(S.subscribe).trim() : "";
  const root = UI.full().g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px" }, root);

  /* ---- right: the video placeholders ---- */
  const CW = 640, CH = 360, CX = 1112, GAP = 56;
  const n = Math.max(1, cards.length), totalH = n * CH + (n - 1) * GAP;
  const cardEls = [];
  const sheens = [];
  for (let i = 0; i < n; i++) {
    const cy = Math.round((1080 - totalH) / 2) + i * (CH + GAP);
    const c = UI.panel(cam, CX, cy, CW, CH, { r: T.r.lg, bg: "rgba(255,255,255,.035)", clip: true });
    /* faint 16:9 inner guide + play mark */
    UI.el({ left: "16px", top: "16px", width: (CW - 34) + "px", height: (CH - 34) + "px", boxSizing: "border-box", borderRadius: T.r.md + "px",
      border: `1px dashed ${T.line}` }, c);
    const pm = UI.el({ left: (CW / 2 - 44) + "px", top: (CH / 2 - 44) + "px", width: "88px", height: "88px", borderRadius: "50%", boxSizing: "border-box",
      background: T.raised, border: `1px solid ${T.line}` }, c);
    const sv = K.svgBox(88, 88, pm, { left: "-1px", top: "-1px" });
    K.svg("path", { d: "M37 30 L60 44 L37 58 Z", fill: T.ink2, "stroke-linejoin": "round", stroke: T.ink2, "stroke-width": 3 }, sv.svg);
    if (cards[i]) {
      const txt = clip(cards[i].toUpperCase(), 18, UI.F.bold, CW - 2 * 24 - 28, 0.12);
      UI.chip(c, txt, 24, CH - 24 - 32, { size: 18, bg: "rgba(255,255,255,.10)", color: T.ink });
    }
    const sh = UI.el({ left: "-400px", top: "-40px", width: "260px", height: (CH + 80) + "px", transform: "skewX(-18deg)",
      background: "linear-gradient(90deg, transparent, rgba(255,255,255,.07), transparent)" }, c);
    cardEls.push(c); sheens.push(sh);
  }

  /* ---- left: headline + subscribe area, centred as a block ---- */
  const LX = 168, LW = 840;
  const tSize = title ? (() => { let s = 76; while (s > 40 && (wrap(title, s, UI.F.black, LW).length > 2)) s -= 2; return s; })() : 0;
  const tAll = title ? wrap(title, tSize, UI.F.black, LW) : [];
  const tLines = tAll.length > 2 ? [tAll[0], clip(tAll.slice(1).join(" "), tSize, UI.F.black, LW)] : tAll;
  const tLh = Math.round(tSize * 1.08);
  const eyeH = eyebrow ? 60 : 0, titleH = tLines.length * tLh, AV = 168, gap = title || eyebrow ? 64 : 0;
  let y = Math.round((1080 - (eyeH + titleH + gap + AV)) / 2);
  const left = [];
  if (eyebrow) {
    const rule = UI.el({ left: LX + "px", top: (y + 12) + "px", width: "48px", height: "4px", borderRadius: "2px", background: T.accent }, cam);
    const eye = UI.label(cam, clip(eyebrow.toUpperCase(), 22, UI.F.bold, LW - 72, 0.14), LX + 72, y, { size: 22, color: T.ink2 });
    left.push(rule, eye); y += eyeH;
  }
  tLines.forEach((l, i) => left.push(UI.text(cam, l, { left: LX + "px", top: (y + i * tLh) + "px", fontFamily: UI.F.black, fontSize: tSize + "px",
    lineHeight: tLh + "px", letterSpacing: "-0.01em" })));
  y += titleH + gap;
  /* subscribe area: the round channel slot (reserved), a turning accent arc, the pill */
  const slot = UI.el({ left: LX + "px", top: y + "px", width: AV + "px", height: AV + "px", borderRadius: "50%", boxSizing: "border-box",
    background: "rgba(255,255,255,.035)", border: `1px dashed ${T.line}` }, cam);
  const arcBox = K.svgBox(AV + 24, AV + 24, cam, { left: (LX - 12) + "px", top: (y - 12) + "px" });
  const r = (AV + 12) / 2, C = 2 * Math.PI * r;
  K.svg("circle", { cx: (AV + 24) / 2, cy: (AV + 24) / 2, r, fill: "none", stroke: T.accent, "stroke-width": 3, "stroke-linecap": "round",
    "stroke-dasharray": `${(C * 0.22).toFixed(1)} ${C.toFixed(1)}` }, arcBox.svg);
  Object.assign(arcBox.box.style, { width: (AV + 24) + "px", height: (AV + 24) + "px", transformOrigin: "50% 50%" });
  left.push(slot, arcBox.box);
  if (subscribe) {
    const txt = clip(subscribe.toUpperCase(), 24, UI.F.bold, LW - AV - 48 - 40, 0.12);
    const pill = UI.chip(cam, txt, LX + AV + 40, y + AV / 2 - 21, { size: 24 });
    left.push(pill);
  }

  /* ---- choreography ---- */
  left.forEach((e, i) => UI.enter(tl, e, t.inAt + 0.06 * i, "rise", { d: 0.55, dy: 14 }));
  cardEls.forEach((c, i) => UI.enter(tl, c, t.inAt + 0.12 + 0.12 * i, "slide", { dx: 40, d: 0.6 }));
  const hold0 = t.inAt + 0.8, hold1 = t.exitAt;
  sheens.forEach((sh, i) => { if (hold1 - hold0 > 0.8) tl.fromTo(sh, { x: 0 }, { x: CW + 700, duration: 1.4, ease: "power2.inOut", immediateRender: false }, hold0 + 0.2 * i); });
  tl.fromTo(arcBox.box, { rotation: -90 }, { rotation: 270, duration: Math.max(1, t.d), ease: "none", immediateRender: false }, 0);
  tl.to(cam, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
