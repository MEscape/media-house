/* sc_trans_push: transition. Spec: {cut?, direction?: left|right|up|down}
   A slab of the scene ground (same deep gradient + faint grid) with an accent leading edge pushes
   in from one side, covers the whole frame at `cut` (default: the middle) and pushes on out the
   other side.  Transparent at start and end, so the edit happens underneath. */
SKINS.sc_trans_push = (P, K, tl) => {
  const S = UI.spec, T = UI.T, d = P.duration;
  const mid = Math.min(Math.max(Number(S.cut) || d / 2, 0.12), d - 0.12), end = d - 0.04;
  const dir = ["left", "right", "up", "down"].includes(S.direction) ? S.direction : "left";
  const horiz = dir === "left" || dir === "right", sgn = dir === "left" || dir === "up" ? -1 : 1;
  const span = horiz ? 1920 : 1080, edge = 14, lead = 40;
  const root = UI.full().g;
  /* the slab, a little longer than the frame so its accent edge leads */
  const W = horiz ? 1920 + lead : 1920, H = horiz ? 1080 : 1080 + lead;
  const slab = UI.el({ left: (horiz ? (sgn < 0 ? 0 : -lead) : 0) + "px", top: (horiz ? 0 : (sgn < 0 ? 0 : -lead)) + "px", width: W + "px", height: H + "px",
    background: "radial-gradient(ellipse at 50% 38%, #23252B 0, #15161A 55%, #0B0C0E 100%)", boxShadow: "0 0 80px rgba(0,0,0,.55)" }, root);
  UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px", opacity: 0.07,
    backgroundImage: "linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)", backgroundSize: "64px 64px" }, slab);
  /* accent edge on the leading side (the side facing the direction of travel) */
  const ed = sgn < 0 ? { [horiz ? "left" : "top"]: "0px" } : { [horiz ? "right" : "bottom"]: "0px" };
  UI.el(Object.assign({ position: "absolute", background: T.accent, width: horiz ? edge + "px" : "1920px", height: horiz ? "1080px" : edge + "px" }, ed), slab);
  UI.el(Object.assign({ position: "absolute", background: T.ink4,
    width: horiz ? "2px" : "1920px", height: horiz ? "1080px" : "2px" },
    sgn < 0 ? { [horiz ? "left" : "top"]: (edge + 10) + "px" } : { [horiz ? "right" : "bottom"]: (edge + 10) + "px" }), slab);

  const prop = horiz ? "x" : "y", far = -sgn * (span + lead + 40);
  tl.set(slab, { [prop]: far, opacity: 1 }, 0);
  tl.fromTo(slab, { [prop]: far }, { [prop]: 0, duration: mid, ease: "power3.in", immediateRender: false }, 0);
  tl.to(slab, { [prop]: sgn * (span + lead + 40), duration: end - mid, ease: "power3.out" }, mid);
  tl.set(slab, { opacity: 0 }, end);
};
