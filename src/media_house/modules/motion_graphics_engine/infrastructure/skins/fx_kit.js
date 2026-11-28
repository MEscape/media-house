/* fx_kit: shared helpers of the VFX overlay parts (sc_fx_*.js), inlined after scene_kit.js.
   An fx part is a TRANSPARENT full-frame layer drawn over the footage (no ground): particles,
   light and graphic accents.  Everything is a pure function of the local time s, computed from
   seeded parameters (K.rng), so any frame can be rendered alone and twice gives the same pixels.
   Drawing goes to one 1920x1080 design canvas scaled into the frame (UI.full()).
   Common spec keys: amount 0..1 (density), x/y 0..1 (anchor of a burst or a target),
   beats [local s] (hits), palette [css colours] (optional override). */
const FX = (() => {
  /* a portrait frame is drawn on its own tall canvas (the whole height, not a 16:9 strip of it) */
  const tall = P.h > P.w, W = tall ? P.w : 1920, H = tall ? P.h : 1080;
  /* the layer: a full-frame group with one canvas; fades in at the entry, out at the exit */
  function layer(tl, o) {
    o = o || {};
    const t = UI.time(o.exit || 0.35), root = tall ? UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px" }) : UI.full().g;
    const box = UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px", opacity: 0 }, root);
    const cv = document.createElement("canvas"); cv.width = W; cv.height = H; cv.className = "abs";
    Object.assign(cv.style, { width: W + "px", height: H + "px" }); box.appendChild(cv);
    const fadeIn = o.fadeIn == null ? 0.18 : o.fadeIn;
    tl.fromTo(box, { opacity: 0 }, { opacity: 1, duration: Math.max(fadeIn, 0.01), ease: "power1.out", immediateRender: false }, Math.max(0, (o.inAt == null ? t.inAt : o.inAt)));
    tl.to(box, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt);
    return { box, ctx: cv.getContext("2d"), t };
  }
  /* call draw(s) for every rendered frame (s = local seconds since the part starts) */
  function drive(tl, d, draw) {
    const st = { s: 0 };
    const f = () => draw(st.s);
    f();
    tl.fromTo(st, { s: 0 }, { s: d, duration: d, ease: "none", immediateRender: false, onUpdate: f }, 0);
  }
  const clamp = (v, a, b) => Math.min(Math.max(v, a), b);
  const num = (v, d) => (v == null || v === "" || !isFinite(Number(v)) ? d : Number(v));
  const amount = (d) => clamp(num(UI.spec.amount, d == null ? 0.5 : d), 0, 1);
  /* the anchor point of the spec in design pixels (x, y are 0..1 of the frame) */
  function point(dx, dy) { return { x: clamp(num(UI.spec.x, dx), 0, 1) * W, y: clamp(num(UI.spec.y, dy), 0, 1) * H }; }
  function palette(def) { const p = UI.spec.palette; return Array.isArray(p) && p.length ? p.map(String) : def; }
  /* hit times (local s): the spec's beats, else the impact */
  function hits(t, n) {
    const b = (UI.spec.beats || []).map(Number).filter((x) => isFinite(x));
    if (b.length) return b.map((x) => clamp(x, 0, t.exitAt - 0.2));
    return Array.from({ length: n || 1 }, (_, i) => t.imp + i * 0.45);
  }
  /* position of a particle launched at s0 from (x0, y0) with velocity (vx, vy), linear drag k,
     gravity g (closed form, so any frame is exact) */
  function fly(p, s) {
    const u = Math.max(0, s), k = p.k || 0.0001, e = (1 - Math.exp(-k * u)) / k, g = p.g || 0;
    return { x: p.x0 + p.vx * e, y: p.y0 + (p.vy + g / k) * e - (g / k) * u };
  }
  const smooth = (x) => { const v = clamp(x, 0, 1); return v * v * (3 - 2 * v); };
  /* life envelope: in over a, hold, out over b (0..1) */
  function life(s, a, len, b) { if (s < 0 || s > len) return 0; return Math.min(1, a > 0 ? s / a : 1, b > 0 ? (len - s) / b : 1); }
  /* a soft radial light */
  function glow(ctx, x, y, r, color, a) {
    if (a <= 0 || r <= 0) return;
    const g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, color); g.addColorStop(1, "rgba(0,0,0,0)");
    ctx.globalAlpha = clamp(a, 0, 1); ctx.fillStyle = g; ctx.fillRect(x - r, y - r, 2 * r, 2 * r); ctx.globalAlpha = 1;
  }
  function rrect(ctx, x, y, w, h, r) {
    ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
  }
  return { W, H, layer, drive, clamp, num, amount, point, palette, hits, fly, smooth, life, glow, rrect };
})();
