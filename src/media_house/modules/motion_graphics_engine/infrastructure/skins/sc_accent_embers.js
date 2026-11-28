/* sc_accent_embers: transparent accent layer over the footage. Spec: {amount?: 0..1, beats?}
   Soft warm embers (round, glowing, never star-shaped sparks) rise slowly from the lower frame,
   sway a little and fade as they climb; a wide warm bloom breathes along the bottom corners and
   swells on each beat (a hit).  The motion is a seamless loop (embers wrap), seeded, calm.
   No ground: the footage stays visible.  Fades in on the entry, out at the exit. */
SKINS.sc_accent_embers = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.4);
  const amount = Math.min(Math.max(S.amount == null || S.amount === "" ? 0.5 : Number(S.amount) || 0, 0), 1);
  const root = UI.full().g, rnd = K.rng((P.seed || 7) + 71);
  const layer = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0 }, root);
  const warm = `color-mix(in srgb, ${T.accent} 70%, ${T.red})`, glow = `color-mix(in srgb, ${T.accent} 55%, ${T.red})`, gold = `color-mix(in srgb, ${T.accent} 55%, #fff)`;
  /* bloom: two wide soft glows low in the corners */
  const blooms = [[-360, 560, glow], [1180, 600, glow]].map(([x, y, c]) => UI.el({ left: x + "px", top: y + "px", width: "1100px", height: "760px",
    borderRadius: "50%", background: `radial-gradient(closest-side, ${c}, transparent)`, opacity: 0.16 }, layer));
  /* embers: start below the frame bottom third, rise at their own speed, wrap seamlessly */
  const n = Math.round(14 + amount * 56);
  const em = [];
  for (let i = 0; i < n; i++) {
    const size = 4 + rnd() * 7 * (rnd() < 0.75 ? 0.6 : 1);
    const c = rnd() < 0.3 ? gold : warm;
    const e = UI.el({ left: "0px", top: "0px", width: size + "px", height: size + "px", borderRadius: "50%", background: c,
      boxShadow: `0 0 ${Math.round(size * 2.6)}px ${Math.round(size * 0.8)}px ${c}`, filter: size > 7 ? "blur(1.2px)" : "none" }, layer);
    em.push({ e, x: rnd() * 1920, y0: 260 + rnd() * 900, v: 50 + rnd() * 90, sway: 8 + rnd() * 22, w: 0.6 + rnd() * 1.2, ph: rnd() * 6.28, tw: 1.4 + rnd() * 2.2 });
  }
  const top = 120, bottom = 1110, span = bottom - top;         // the track an ember climbs before it wraps (below the frame)
  const st = { s: 0 };
  const draw = () => {
    const s = st.s;
    em.forEach((m) => {
      const y = top + (((m.y0 - m.v * s - top) % span) + span) % span;
      const x = m.x + Math.sin(s * m.w + m.ph) * m.sway;
      const h = Math.min(1, Math.max(0, (y - top) / 520), Math.max(0, (bottom - y) / 90));   // fade as it climbs
      const tw = 0.65 + 0.35 * Math.sin(s * m.tw + m.ph * 1.3);  // smooth twinkle, not a flicker
      m.e.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
      m.e.style.opacity = (h * tw).toFixed(3);
    });
  };
  draw();
  tl.fromTo(st, { s: 0 }, { s: t.d, duration: t.d, ease: "none", immediateRender: false, onUpdate: draw }, 0);
  tl.fromTo(layer, { opacity: 0 }, { opacity: 1, duration: 0.6, ease: "power2.out", immediateRender: false }, t.inAt);
  tl.to(layer, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt);
  /* hits: the bloom swells and settles (never a flash) */
  const hits = (S.beats || []).length ? UI.beats(S.beats.length, t.inAt + 0.3, t.exitAt - 0.6) : [];
  blooms.forEach((b) => {
    tl.to(b, { opacity: 0.3, duration: 0.8, ease: "sine.inOut" }, t.inAt);
    hits.forEach((h) => {
      tl.to(b, { opacity: 0.62, scale: 1.08, duration: 0.18, ease: "power2.out" }, h);
      tl.to(b, { opacity: 0.3, scale: 1, duration: 0.7, ease: "power2.inOut" }, h + 0.18);
    });
  });
};
