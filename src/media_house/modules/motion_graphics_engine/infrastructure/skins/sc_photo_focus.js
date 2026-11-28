/* sc_photo_focus: a supplied still (shelf or vitrine photo, brochure page, screenshot) shown large
   with a slow Ken-Burns move that ends zoomed onto a region of it.  Spec + 1 image:
   {regions: [{x, y, w, h, label?}], credit?, beats?}
   x, y, w, h: the region as a share (0-1) of the picture.  The photo sits in a glass window (its
   own blurred copy fills any letterbox); the camera glides from the whole picture onto region 1,
   a soft spotlight dims the rest, an accent ring and an optional label chip mark the region.  More
   regions: the camera pans from one to the next on the beats, the spotlight glides with it.  A
   small credit chip names the source.  Full zone: a 1920x1080 scene on the ground; any other zone
   (side): a window in the room.  The picture's size is read when it has loaded; until then the
   camera has nothing to draw. */
SKINS.sc_photo_focus = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const clamp = (v, a, b) => Math.min(Math.max(v, a), b);
  const num = (v, d) => { const n = Number(v); return isFinite(n) ? n : d; };
  const regs = (Array.isArray(S.regions) ? S.regions : []).filter((r) => r && typeof r === "object").slice(0, 6).map((r) => {
    const x = clamp(num(r.x, 0), 0, 0.99), y = clamp(num(r.y, 0), 0, 0.99);
    return { x, y, w: clamp(num(r.w, 1), 0.01, 1 - x), h: clamp(num(r.h, 1), 0.01, 1 - y), label: r.label == null ? "" : String(r.label).trim() };
  });
  const n = regs.length;
  const full = P.zone.width >= 1500 && P.zone.height >= 850;
  let root, W, H, win;
  if (full) {
    root = UI.full().g; UI.ground(tl, root, { exit: t.ex });
    W = 1728; H = 936; win = UI.panel(root, 96, 72, W, H, { r: T.r.xl, clip: true });
  } else {
    W = 600; H = 680; root = UI.room(W, H).g; win = UI.panel(root, 0, 0, W, H, { r: T.r.xl, clip: true });
  }
  const chipSize = full ? 22 : 18, pad = full ? 32 : 24;
  const src = (P.images || [])[0] || "";

  /* layers: blurred fill, the photo, spotlight, ring, chips, inner vignette, credit */
  const fill = UI.el({ left: "-60px", top: "-60px", width: (W + 120) + "px", height: (H + 120) + "px", filter: "blur(34px) brightness(.42) saturate(.85)" }, win, "img");
  fill.style.objectFit = "cover";
  const pic = UI.el({ left: "0px", top: "0px", transformOrigin: "0 0" }, win, "img");
  const spot = UI.el({ left: "0px", top: "0px", width: "10px", height: "10px", borderRadius: T.r.md + "px", boxShadow: "0 0 70px 2400px rgba(0,0,0,.55)", opacity: 0 }, win);
  const ring = UI.el({ left: "0px", top: "0px", width: "10px", height: "10px", borderRadius: T.r.md + "px", boxSizing: "border-box",
    border: `3px solid ${T.accent}`, boxShadow: `0 0 0 1px rgba(0,0,0,.25), 0 0 24px ${T.accent}55`, opacity: 0 }, win);
  const chips = regs.map((r) => (r.label ? UI.chip(win, r.label.length > 34 ? r.label.slice(0, 33).trimEnd() + "…" : r.label, 0, 0, { size: chipSize }) : null));
  chips.forEach((c) => { if (c) c.style.boxShadow = "0 8px 22px rgba(0,0,0,.45)"; });
  UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px", pointerEvents: "none",
    background: "radial-gradient(ellipse 80% 75% at 50% 50%, rgba(0,0,0,0) 60%, rgba(0,0,0,.32) 100%)" }, win);
  let credit = null;
  if (S.credit != null && String(S.credit).trim()) {
    const cs = full ? 18 : 15, ct = String(S.credit).trim(), maxW = W - pad * 2 - 28;
    const size = UI.fitSize(ct, maxW, cs, 12, UI.F.regular), cw = Math.min(maxW, Math.ceil(UI.measure(ct, size, UI.F.regular))) + 28, ch = Math.round(size * 2);
    credit = UI.el({ left: pad + "px", top: (H - pad - ch) + "px", width: cw + "px", height: ch + "px", borderRadius: ch / 2 + "px",
      background: "rgba(16,17,20,.72)", border: `1px solid ${T.line}` }, win);
    UI.text(credit, ct, { left: "14px", top: "0px", width: (cw - 28) + "px", height: ch + "px", lineHeight: ch + "px", fontSize: size + "px",
      fontFamily: UI.F.regular, color: T.ink2, overflow: "hidden", textOverflow: "ellipsis" });
  }
  if (src) { fill.src = src; }

  /* camera: k = 0 the whole picture, k = i + 1 region i; push = slow Ken-Burns creep */
  const cam = { k: 0, push: 1 };
  let pw = 0, ph = 0;
  const view = (i) => {                              // i = 0 overview, else region i - 1
    const s0 = Math.min(W / pw, H / ph);
    if (i <= 0) return { cx: 0.5, cy: 0.5, z: 1 };
    const r = regs[i - 1], fillShare = full ? 0.46 : 0.6;
    return { cx: r.x + r.w / 2, cy: r.y + r.h / 2, z: clamp(Math.min(fillShare * W / (r.w * pw * s0), fillShare * H / (r.h * ph * s0)), 1, 3.4) };
  };
  const place = () => {                              // current transform: {s, left, top}
    const s0 = Math.min(W / pw, H / ph), i0 = Math.floor(cam.k), f = cam.k - i0;
    const a = view(i0), b = f > 0 ? view(Math.min(i0 + 1, n)) : a;
    const z = Math.exp(Math.log(a.z) + (Math.log(b.z) - Math.log(a.z)) * f) * cam.push;
    const cx = a.cx + (b.cx - a.cx) * f, cy = a.cy + (b.cy - a.cy) * f;
    const s = s0 * z, dw = pw * s, dh = ph * s;
    const left = dw > W ? clamp(W / 2 - cx * dw, W - dw, 0) : (W - dw) / 2;
    const top = dh > H ? clamp(H / 2 - cy * dh, H - dh, 0) : (H - dh) / 2;
    return { s, left, top, dw, dh };
  };
  const rectOf = (r, m, padPx) => ({ x: m.left + r.x * m.dw - padPx, y: m.top + r.y * m.dh - padPx, w: r.w * m.dw + padPx * 2, h: r.h * m.dh + padPx * 2 });
  const render = () => {
    if (!pw || !ph) return;
    const m = place();
    pic.style.transform = `translate(${m.left}px, ${m.top}px) scale(${m.s})`;
    if (!n) return;
    /* spotlight + ring follow the region between the two nearest stops */
    const i0 = clamp(Math.floor(cam.k), 1, n), f = cam.k >= 1 ? cam.k - Math.floor(cam.k) : 0;
    const ra = rectOf(regs[i0 - 1], m, 10), rb = f > 0 && i0 < n ? rectOf(regs[i0], m, 10) : ra;
    const R0 = { x: ra.x + (rb.x - ra.x) * f, y: ra.y + (rb.y - ra.y) * f, w: ra.w + (rb.w - ra.w) * f, h: ra.h + (rb.h - ra.h) * f };
    /* keep the ring inside the window (a region on the picture's edge) */
    const x0 = Math.max(R0.x, 4), y0 = Math.max(R0.y, 4), R = { x: x0, y: y0, w: Math.min(R0.x + R0.w, W - 4) - x0, h: Math.min(R0.y + R0.h, H - 4) - y0 };
    [spot, ring].forEach((e) => Object.assign(e.style, { left: R.x + "px", top: R.y + "px", width: R.w + "px", height: R.h + "px" }));
    chips.forEach((c, i) => {
      if (!c) return;
      const q = rectOf(regs[i], m, 10), low = H - pad - (credit ? 48 : 0);
      let y = q.y + q.h + 14;
      if (y + c._h > low) y = q.y - 14 - c._h;
      c.style.left = clamp(q.x + q.w / 2 - c._w / 2, pad, W - pad - c._w) + "px";
      c.style.top = clamp(y, pad, H - pad - c._h) + "px";
    });
  };
  pic.onload = () => {
    pw = pic.naturalWidth; ph = pic.naturalHeight;
    Object.assign(pic.style, { width: pw + "px", height: ph + "px" });
    render();
  };
  if (src) pic.src = src;

  /* timing: arrival on each region at its beat; moves are slow and eased, never a jump */
  const arr = UI.beats(n, Math.max(t.imp + 0.9, t.inAt + 1.6), t.exitAt - 0.8);
  for (let i = 1; i < n; i++) arr[i] = Math.max(arr[i], arr[i - 1] + 0.9);
  const go = (to, at, d, ease) => tl.to(cam, { k: to, duration: d, ease, onUpdate: render }, at);
  UI.enter(tl, win, t.inAt, "scale", { d: 0.7, from: 0.97 });
  tl.fromTo(cam, { push: 1 }, { push: 1.05, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false, onUpdate: render }, t.inAt);
  if (n) {
    const first = Math.max(t.inAt + 0.15, arr[0] - 3.2);
    go(1, first, arr[0] - first, "sine.inOut");
    tl.fromTo(spot, { opacity: 0 }, { opacity: 1, duration: 0.6, ease: "power2.out", immediateRender: false }, arr[0] - 0.45);
    const offs = [];
    for (let i = 1; i < n; i++) {
      const d = clamp(arr[i] - arr[i - 1] - 0.35, 0.55, 1.2);
      go(i + 1, arr[i] - d, d, "power2.inOut");
      offs.push(arr[i] - d - 0.05);
    }
    offs.push(t.exitAt);
    regs.forEach((r, i) => {
      tl.fromTo(ring, { opacity: 0, scale: 1.04 }, { opacity: 1, scale: 1, duration: 0.4, ease: "expo.out", immediateRender: false }, arr[i] - 0.05);
      if (i < n - 1) tl.to(ring, { opacity: 0, duration: 0.2, ease: "power2.in" }, offs[i] - 0.15);
      const c = chips[i];
      if (c) {
        tl.set(c, { opacity: 0 }, 0);
        tl.fromTo(c, { opacity: 0, y: 8 }, { opacity: 1, y: 0, duration: 0.45, ease: "expo.out", immediateRender: false }, arr[i] + 0.1);
        if (i < n - 1) tl.to(c, { opacity: 0, duration: 0.2, ease: "power2.in" }, offs[i] - 0.15);
      }
    });
    tl.set(ring, { opacity: 0 }, 0);
  }
  if (credit) UI.enter(tl, credit, t.inAt + 0.35, "rise", { d: 0.5, dy: 8 });
  render();
  UI.leave(tl, win);
};
