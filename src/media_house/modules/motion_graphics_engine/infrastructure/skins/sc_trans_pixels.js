/* sc_trans_pixels: transition (pixel dissolve). Spec: {cut?, size?}
   The frame breaks into square blocks (default 120 px at 1080p) that switch on in a seeded order
   until the frame is covered at `cut` (default: the middle), then switch off in another order.
   Blocks are the dark ground tones; a rare few flash the accent on their way in.  Stepped, no easing
   (that IS the pixel look).  Transparent at start and end. */
SKINS.sc_trans_pixels = (P, K, tl) => {
  const S = UI.spec, T = UI.T, d = P.duration;
  const mid = Math.min(Math.max(Number(S.cut) || d / 2, 0.12), d - 0.12), end = d - 0.04;
  const size = Math.min(Math.max(Number(S.size) || 120, 60), 240);
  const cols = Math.ceil(1920 / size), rows = Math.ceil(1080 / size);
  const root = UI.full().g, rnd = K.rng((P.seed || 7) + 31);
  const tones = [T.surfaceSolid, "#15161A", "#1B1C21", "#0B0C0E"];      // the ground's own tones
  const inW = mid * 0.82, outW = (end - mid) * 0.82;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const b = UI.el({ left: c * size + "px", top: r * size + "px", width: size + "px", height: size + "px",
        background: tones[Math.floor(rnd() * tones.length)], opacity: 0 }, root);
      /* a soft centre bias: blocks near the middle arrive a little earlier and leave later */
      const dx = (c + 0.5) / cols - 0.5, dy = (r + 0.5) / rows - 0.5, centre = Math.min(1, Math.hypot(dx, dy) * 1.6);
      const tin = Math.min(mid - 0.03, (0.35 * centre + 0.65 * rnd()) * inW);
      const tout = mid + 0.02 + (0.35 * (1 - centre) + 0.65 * rnd()) * outW;
      tl.set(b, { opacity: 1 }, tin);
      if (rnd() < 0.025) { const bg = b.style.background; tl.set(b, { background: T.accent }, tin); tl.set(b, { background: bg }, Math.min(mid - 0.01, tin + 0.07)); tl.set(b, { background: bg }, 0); }
      tl.set(b, { opacity: 0 }, Math.min(end, tout));
    }
  }
};
