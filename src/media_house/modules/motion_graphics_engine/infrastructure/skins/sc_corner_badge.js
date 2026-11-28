/* sc_corner_badge: a small badge that slides into a corner over the footage. Spec + 0..1 image:
   {text?, corner?: tl|tr|bl|br}
   A dark-glass badge: the supplied logo (as supplied, contained on a white tile so any logo reads)
   and/or a short text.  It is revealed from its edge (clip + short slide), an accent line grows
   along its bottom, it holds still and fades at the exit.  Without a logo the text badge gets an
   accent tick instead; without a text the badge is the logo tile alone.  No ground. */
SKINS.sc_corner_badge = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.3);
  const corner = ["tl", "tr", "bl", "br"].includes(S.corner) ? S.corner : "tr";
  const right = corner[1] === "r", bottom = corner[0] === "b";
  const logo = (P.images || []).length > 0;
  const clip = (s, size, fam, w) => { s = String(s); if (UI.measure(s, size, fam) <= w) return s; while (s.length > 1 && UI.measure(s + "…", size, fam) > w) s = s.slice(0, -1); return s.trimEnd() + "…"; };
  const text = S.text == null ? "" : String(S.text).trim();
  const H = 96, pad = 10, IH = H - 2 * pad - 16, MAXT = 460;
  const tSize = text ? UI.fitSize(text, MAXT, 28, 20, UI.F.bold) : 0;
  const tTxt = text ? clip(text, tSize, UI.F.bold, MAXT) : "";
  const MX = 72, MY = 56;
  const root = UI.full().g;
  const box = UI.panel(root, 0, 0, 10, H, { r: T.r.lg, bg: "rgba(16,17,20,.86)", clip: true });
  let tile = null, im = null;
  if (logo) {
    tile = UI.el({ left: pad + "px", top: pad + "px", height: (H - 2 * pad) + "px", borderRadius: T.r.md + "px", background: L.card }, box);
    im = UI.el({ left: "14px", top: "8px", height: IH + "px", objectFit: "contain" }, tile, "img");   // the logo as supplied: no edge, no shadow
  } else if (text) {
    UI.el({ left: "20px", top: (H - 28) / 2 + "px", width: "4px", height: "28px", borderRadius: "2px", background: T.accent }, box);
  }
  const label = text ? UI.text(box, tTxt, { top: Math.round((H - tSize * 1.15) / 2) + "px", fontSize: tSize + "px", color: T.ink }) : null;
  const line = UI.el({ left: "0px", top: (H - 3) + "px", height: "3px", background: T.accent, transformOrigin: right ? "100% 50%" : "0 50%" }, box);
  /* layout from the logo's aspect (re-run once the picture is loaded, before the first frame) */
  const layout = (aspect) => {
    const LW = Math.round(Math.min(Math.max(IH * aspect, IH * 0.8), 200)), TW = logo ? LW + 28 : 0;
    const tx = logo ? pad + TW + 24 : 40;
    const w = Math.ceil(text ? tx + UI.measure(tTxt, tSize, UI.F.bold) + 28 : pad * 2 + TW);
    const x = right ? 1920 - MX - w : MX, y = bottom ? 1080 - MY - H : MY;
    Object.assign(box.style, { left: x + "px", top: y + "px", width: w + "px" });
    if (tile) { tile.style.width = TW + "px"; im.style.width = LW + "px"; }
    if (label) label.style.left = tx + "px";
    line.style.width = w + "px";
  };
  layout(1.6);
  if (logo) {
    const pic = new Image();
    pic.onload = () => layout(pic.naturalWidth / Math.max(1, pic.naturalHeight));
    pic.src = P.images[0]; im.src = P.images[0];
  }
  /* reveal from the corner's edge */
  const hidden = right ? "inset(0 0 0 100%)" : "inset(0 100% 0 0)";
  tl.set(box, { opacity: 0 }, 0);
  tl.set(box, { opacity: 1 }, t.inAt);
  tl.fromTo(box, { clipPath: hidden, x: right ? 24 : -24 }, { clipPath: "inset(0 0% 0 0%)", x: 0, duration: 0.6, ease: "expo.out", immediateRender: false }, t.inAt);
  if (label) UI.enter(tl, label, t.inAt + 0.16, "rise", { d: 0.5, dy: 8 });
  tl.fromTo(line, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, t.inAt + 0.2);
  tl.to(box, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
