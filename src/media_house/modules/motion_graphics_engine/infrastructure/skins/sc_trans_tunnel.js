/* sc_trans_tunnel: transition (zoom tunnel). Spec: {cut?}
   A 16:9 iris (rounded, the ground outside it) closes toward the centre while hairline frames fly
   outward past the camera, as if zooming into the picture; at `cut` (default: the middle) the iris
   is shut, then it opens again from the centre into the next shot.  Transparent at start and end. */
SKINS.sc_trans_tunnel = (P, K, tl) => {
  const S = UI.spec, T = UI.T, d = P.duration;
  const mid = Math.min(Math.max(Number(S.cut) || d / 2, 0.12), d - 0.12), end = d - 0.04;
  const root = UI.full().g;
  /* the iris: a transparent rounded hole whose huge spread shadow is the covering ground */
  const hole = UI.el({ left: "960px", top: "540px", width: "0px", height: "0px", borderRadius: T.r.xl + "px",
    boxShadow: "0 0 0 2600px #121317", opacity: 0 }, root);
  const ring = UI.el({ left: "960px", top: "540px", width: "0px", height: "0px", boxSizing: "border-box", borderRadius: T.r.xl + "px",
    border: `4px solid ${T.accent}`, opacity: 0 }, root);
  const st = { k: 1.25 };
  const draw = () => {
    const w = Math.max(0, 1920 * st.k), h = w * 9 / 16;
    const css = { left: (960 - w / 2) + "px", top: (540 - h / 2) + "px", width: w + "px", height: h + "px" };
    Object.assign(hole.style, css); Object.assign(ring.style, css);
    ring.style.opacity = st.k > 0.015 && st.k < 1.02 ? "0.9" : "0";
  };
  draw();
  tl.set(hole, { opacity: 1 }, 0);
  tl.fromTo(st, { k: 1.25 }, { k: 0, duration: mid, ease: "power3.in", immediateRender: false, onUpdate: draw }, 0);
  tl.to(st, { k: 1.25, duration: end - mid, ease: "power3.out", onUpdate: draw }, mid);
  tl.set(hole, { opacity: 0 }, end); tl.set(ring, { opacity: 0 }, end);
  /* depth: hairline frames on the ground fly outward (they start small at the centre) */
  for (let i = 0; i < 5; i++) {
    const f = UI.el({ left: "480px", top: "270px", width: "960px", height: "540px", boxSizing: "border-box", borderRadius: T.r.xl + "px",
      border: `2px solid ${i === 2 ? T.accent : T.ink4}`, opacity: 0 }, root);
    const at = 0.06 + (i / 5) * (end - 0.36), dur = Math.min(0.3, end - at - 0.02);
    tl.set(f, { opacity: 0, scale: 0.08 }, 0);
    tl.fromTo(f, { opacity: 0 }, { opacity: 0.85, duration: 0.05, ease: "none", immediateRender: false }, at);
    tl.fromTo(f, { scale: 0.08 }, { scale: 2.4, duration: dur, ease: "power2.in", immediateRender: false }, at);
    tl.to(f, { opacity: 0, duration: dur * 0.5, ease: "power2.in" }, at + dur * 0.5);
  }
  /* the frames must sit above the ground but under nothing else */
  root.appendChild(ring);
};
