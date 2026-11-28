/* sc_trans_shape: transition (shape mask wipe). Spec: {cut?, shape?: circle|square, origin?: [x, y]}
   A ground-coloured shape with a thin accent rim grows from `origin` (0..1 of the frame, default
   the centre) until it covers the frame at `cut` (default: the middle); then a hole of the same
   shape opens from the same point and reveals the next shot.  Transparent at start and end. */
SKINS.sc_trans_shape = (P, K, tl) => {
  const S = UI.spec, T = UI.T, d = P.duration;
  const mid = Math.min(Math.max(Number(S.cut) || d / 2, 0.12), d - 0.12), end = d - 0.04;
  const o = Array.isArray(S.origin) && S.origin.length === 2 ? S.origin.map(Number) : [0.5, 0.5];
  const ox = 1920 * Math.min(Math.max(isFinite(o[0]) ? o[0] : 0.5, 0), 1), oy = 1080 * Math.min(Math.max(isFinite(o[1]) ? o[1] : 0.5, 0), 1);
  const square = S.shape === "square";
  /* half-size that covers the frame from the origin (circle: farthest corner; square: max axis) */
  const far = square ? Math.max(ox, 1920 - ox, oy, 1080 - oy) + 24
    : Math.max(...[[0, 0], [1920, 0], [0, 1080], [1920, 1080]].map(([x, y]) => Math.hypot(x - ox, y - oy))) + 24;
  const rad = (r) => (square ? Math.min(T.r.xl * 3, r * 0.18) : r) + "px";
  const root = UI.full().g;
  const disc = UI.el({ left: ox + "px", top: oy + "px", width: "0px", height: "0px", background: "#121317", boxSizing: "border-box",
    border: `6px solid ${T.accent}`, opacity: 0 }, root);
  const hole = UI.el({ left: ox + "px", top: oy + "px", width: "0px", height: "0px", boxSizing: "border-box",
    boxShadow: "0 0 0 3000px #121317", border: `6px solid ${T.accent}`, opacity: 0 }, root);
  const size = (e, r) => Object.assign(e.style, { left: (ox - r) + "px", top: (oy - r) + "px", width: 2 * r + "px", height: 2 * r + "px", borderRadius: rad(r),
    borderWidth: (r < 4 ? 0 : 6) + "px" });
  const a = { r: 0 }, b = { r: 0 };
  tl.set(disc, { opacity: 1 }, 0);
  tl.fromTo(a, { r: 0 }, { r: far, duration: mid, ease: "power3.in", immediateRender: false, onUpdate: () => size(disc, a.r) }, 0);
  tl.set(disc, { opacity: 0 }, mid); tl.set(hole, { opacity: 1 }, mid);
  tl.fromTo(b, { r: 0 }, { r: far, duration: end - mid, ease: "power3.out", immediateRender: false, onUpdate: () => size(hole, b.r) }, mid);
  tl.set(hole, { opacity: 0 }, end);
  size(disc, 0); size(hole, 0);
};
