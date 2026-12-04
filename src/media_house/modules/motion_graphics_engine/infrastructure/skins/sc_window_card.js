/* sc_window_card: a recording shown small in a rounded window on the channel's black grid ground.
   Spec + 0..1 image (a logo): {title?, url?, hole?: [x, y, w, h], ins?, tail?}
   The clip that plays beneath (a screen recording, a clip) is placed in `hole` by whoever made
   it; this graphic paints the channel ground (dark grid, ember glow, rising sparks) everywhere
   else, so the recording sits small on a designed background instead of filling the frame.
   Above the window: the logo on a white tile and the address; below it: the title.  The ground
   comes in over `ins` s, the window opens with a small scale-up, and at the end it grows past the
   frame, which hands the picture back to the footage underneath.  Local time 0 = the start.
   Built for the 16:9 frame; transparent only through the window and after the end. */
SKINS.sc_window_card = (P, K, tl) => {
  const S = UI.spec, T = UI.T, F = UI.F, d = P.duration;
  const ins = Math.min(Math.max(Number(S.ins) || 0.6, 0.3), d / 4);
  const tail = Math.min(Math.max(Number(S.tail) || 0.9, 0.5), d / 3);
  const hole = Array.isArray(S.hole) && S.hole.length === 4 ? S.hole.map(Number) : [410, 190, 1100, 560];
  const title = String(S.title || ""), url = String(S.url || "");
  const logo = (P.images || [])[0];
  const R = 22;
  const root = UI.full().g;
  const win = { x: hole[0], y: hole[1], w: hole[2], h: hole[3], r: R };
  const outer = [[0, 0], [1920, 0], [1920, 1080], [0, 1080]];
  const pathFor = (o) => {
    const x = o.x, y = o.y, w = o.w, h = o.h, r = Math.min(o.r, w / 2, h / 2);
    return `path(evenodd, "M0 0H1920V1080H0Z M${x + r} ${y}H${x + w - r}A${r} ${r} 0 0 1 ${x + w} ${y + r}V${y + h - r}A${r} ${r} 0 0 1 ${x + w - r} ${y + h}H${x + r}A${r} ${r} 0 0 1 ${x} ${y + h - r}V${y + r}A${r} ${r} 0 0 1 ${x + r} ${y}Z")`;
  };
  const ground = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0,
    background: "radial-gradient(ellipse at 50% 38%, #23252B 0, #15161A 55%, #0B0C0E 100%)" }, root);
  UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0.07,
    backgroundImage: "linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)", backgroundSize: "64px 64px" }, ground);
  UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0.26,
    background: "radial-gradient(ellipse 70% 38% at 50% 108%, #FF6A1A 0, rgba(255,106,26,.35) 45%, rgba(0,0,0,0) 100%)" }, ground);
  /* sparks rising from the floor: fixed seeds, no randomness */
  let seed = 11;
  const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
  for (let i = 0; i < 44; i++) {
    const size = 3 + Math.round(rnd() * 5), x = Math.round(rnd() * 1900), rise = 500 + Math.round(rnd() * 650);
    const t0 = rnd() * Math.max(1, d - 1), life = 1.2 + rnd() * 1.6, sway = (rnd() - 0.5) * 120;
    const sp = UI.el({ left: x + "px", top: "1080px", width: size + "px", height: size + "px", borderRadius: "50%", opacity: 0,
      background: rnd() > 0.35 ? "#FFB347" : "#FF6A1A", boxShadow: "0 0 " + (size * 3) + "px rgba(255,140,40,.85)" }, ground);
    tl.fromTo(sp, { y: 0, x: 0, opacity: 0 }, { y: -rise, x: sway, opacity: 0.95, duration: life * 0.35, ease: "power1.out", immediateRender: false }, t0);
    tl.to(sp, { y: -rise - 160, x: sway * 1.6, opacity: 0, duration: life * 0.65, ease: "power1.in" }, t0 + life * 0.35);
  }
  ground.style.clipPath = pathFor(win);
  tl.set(ground, { opacity: 0 }, 0);
  tl.fromTo(ground, { opacity: 0 }, { opacity: 1, duration: ins, ease: "power2.out", immediateRender: false }, 0);
  /* the window: opens from a smaller rectangle, grows past the frame at the end */
  const ring = UI.el({ left: win.x + "px", top: win.y + "px", width: win.w + "px", height: win.h + "px", borderRadius: R + "px", opacity: 0,
    boxSizing: "border-box", border: `4px solid ${T.accent}`, boxShadow: "0 0 60px rgba(244,222,25,.25)" }, root);
  const sync = () => {
    ground.style.clipPath = pathFor(win);
    Object.assign(ring.style, { left: win.x + "px", top: win.y + "px", width: win.w + "px", height: win.h + "px", borderRadius: Math.min(win.r, win.w / 2, win.h / 2) + "px" });
  };
  const cx = hole[0] + hole[2] / 2, cy = hole[1] + hole[3] / 2;
  const small = { x: cx - hole[2] * 0.4, y: cy - hole[3] * 0.4, w: hole[2] * 0.8, h: hole[3] * 0.8 };
  Object.assign(win, small);
  sync();
  tl.set(ring, { opacity: 0 }, 0);
  tl.set(ring, { opacity: 1 }, ins * 0.5);
  tl.fromTo(win, { x: small.x, y: small.y, w: small.w, h: small.h, r: R },
    { x: hole[0], y: hole[1], w: hole[2], h: hole[3], r: R, duration: 0.7, ease: "expo.out", immediateRender: false, onUpdate: sync }, ins * 0.5);
  const big = { x: -300, y: -170, w: 2520, h: 1420 };
  tl.fromTo(win, { x: hole[0], y: hole[1], w: hole[2], h: hole[3], r: R },
    { x: big.x, y: big.y, w: big.w, h: big.h, r: 60, duration: 0.8, ease: "power3.in", immediateRender: false, onUpdate: sync }, d - tail - 0.4);
  tl.to(ring, { opacity: 0, duration: 0.25, ease: "none" }, d - tail + 0.1);
  tl.to(ground, { opacity: 0, duration: 0.25, ease: "none" }, d - tail + 0.1);
  /* above the window: the logo on a white tile and the address; below it: the title */
  const bits = [];
  if (logo) {
    const tile = UI.el({ left: hole[0] + "px", top: (hole[1] - 92) + "px", height: "72px", width: "280px", borderRadius: "14px", background: T.surfaceSolid, backgroundColor: "#fff", opacity: 0 }, root);
    const im = UI.el({ left: "16px", top: "8px", height: "56px", width: "248px", objectFit: "contain" }, tile, "img");
    im.src = logo;
    bits.push(tile);
  }
  if (url) bits.push(UI.text(root, url, { left: (hole[0] + hole[2] - 520) + "px", top: (hole[1] - 80) + "px", width: "520px", textAlign: "right", fontSize: "40px", fontFamily: F.black, color: T.accent, letterSpacing: "0.04em" }));
  if (title) bits.push(UI.text(root, title.toUpperCase(), { left: hole[0] + "px", top: (hole[1] + hole[3] + 28) + "px", fontSize: "34px", fontFamily: F.bold, color: T.ink2, letterSpacing: "0.14em" }));
  bits.forEach((e, i) => {
    tl.set(e, { opacity: 0 }, 0);
    tl.fromTo(e, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.5, ease: "expo.out", immediateRender: false }, ins + 0.25 + 0.08 * i);
    tl.to(e, { opacity: 0, duration: 0.25 }, d - tail - 0.5);
  });
};
