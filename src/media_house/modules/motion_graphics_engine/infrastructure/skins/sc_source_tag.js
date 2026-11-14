/* sc_source_tag: a quiet footnote chip, bottom-left of the band. Spec: {text, kind: source|approx|example}
   kind sets a small drawn glyph (document / approx sign / calculator); the text is set as given,
   >= 20 px, one line (ellipsis if it cannot fit).  Fades in with a short wipe and then holds still. */
SKINS.sc_source_tag = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const text = String(S.text == null ? "" : S.text).trim().replace(/\s+/g, " ");
  const kind = ["source", "approx", "example"].includes(S.kind) ? S.kind : "source";
  const W = 1690, H = 238, h = 46, padX = 16, gs = 22, gap = 10;
  const R = UI.room(W, H, "left", "bottom"), G = R.g;
  const maxW = Math.round(W * 0.6), maxText = maxW - padX * 2 - gs - gap;
  const size = UI.fitSize(text, maxText, 22, 20, UI.F.regular);
  let shown = text;
  if (UI.measure(shown, size, UI.F.regular) > maxText) {
    const ch = Array.from(text);
    while (ch.length > 1 && UI.measure(ch.join("").trimEnd() + "…", size, UI.F.regular) > maxText) ch.pop();
    shown = ch.join("").trimEnd() + "…";
  }
  const w = Math.round(padX * 2 + gs + gap + UI.measure(shown, size, UI.F.regular) + 2);
  const tag = UI.panel(G, 0, H - h, w, h, { r: T.r.md, bg: "rgba(16,17,20,.80)", line: T.line2, shadow: T.shadowSoft });

  /* glyphs on the kit's 24 grid, stroke 2 */
  const GLYPH = {
    source: "M7 3h7.5L18 6.5V21H7zM14 3v4h4M10 11.5h5M10 15h5M10 18.5h3",
    approx: "M5 9.5c2.2-2 4.6-2 7 0s4.8 2 7 0M5 15c2.2-2 4.6-2 7 0s4.8 2 7 0",
    example: "M6 3h12v18H6zM9 6.5h6v3H9zM9 13h.01M12 13h.01M15 13h.01M9 17h.01M12 17h.01M15 17h.01",
  };
  const sv = K.svgBox(gs, gs, tag, { left: padX + "px", top: ((h - gs) / 2) + "px" });
  K.svg("path", { d: GLYPH[kind], fill: "none", stroke: T.ink2, "stroke-width": kind === "example" ? 2 : 2, "stroke-linecap": "round", "stroke-linejoin": "round",
    transform: `scale(${gs / 24})`, "vector-effect": "non-scaling-stroke" }, sv.svg);
  const txt = UI.text(tag, shown, { left: (padX + gs + gap) + "px", top: "0px", height: h + "px", lineHeight: h + "px", fontSize: size + "px",
    fontFamily: UI.F.regular, color: kind === "source" ? T.ink : T.ink2, letterSpacing: "0.01em", fontVariantNumeric: "tabular-nums" });

  /* choreography: fade + short wipe; then it holds still (a footnote does not perform) */
  const at = Math.max(0, t.imp - 0.35);
  tl.fromTo(tag, { opacity: 0, clipPath: `inset(0 ${w - 40}px 0 0 round ${T.r.md}px)` },
    { opacity: 1, clipPath: `inset(0 0px 0 0 round ${T.r.md}px)`, duration: 0.5, ease: "expo.out", immediateRender: false }, at);
  tl.set(tag, { opacity: 0 }, 0);
  tl.set(tag, { clipPath: "none" }, at + 0.52);   // the soft shadow is not clipped while it holds
  UI.enter(tl, txt, at + 0.1, "rise", { d: 0.4, dy: 6 });
  tl.to(tag, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
