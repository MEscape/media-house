/* sc_video_call: a generic video-call grid (invented neutral UI, no platform look), full screen.
   Spec: {people: [{name, muted?}], title?, active?: [index, ...], beats?}  + 0..9 pictures
   Tiles (1..9) build in a cascade; person i shows picture i (cover) or initials.  On each beat the
   speaker named in `active` (0-based, default the first person) gets the accent ring.  A neutral
   control bar sits below; muted people carry a struck mic. */
SKINS.sc_video_call = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const people = (Array.isArray(S.people) ? S.people : []).map((p) => (p && typeof p === "object" ? p : { name: p }))
    .filter((p) => p.name != null && String(p.name).trim()).slice(0, 9).map((p) => ({ name: String(p.name).trim(), muted: !!p.muted }));
  const title = S.title != null ? String(S.title).trim() : "";
  const n = Math.max(1, people.length);
  let act = (Array.isArray(S.active) ? S.active : []).map(Number).filter((i) => Number.isInteger(i) && i >= 0 && i < people.length);
  if (!act.length) act = [0];
  const fit1 = (s, size, fam, w) => { let x = String(s); while (x.length > 1 && UI.measure(x, size, fam) > w) x = x.slice(0, -2) + "…"; return x; };
  const initials = (s) => s.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => Array.from(w)[0].toUpperCase()).join("") || "•";
  const ico = (parent, d, x, y, size, color) => {
    const sv = K.svgBox(size, size, parent, { left: x + "px", top: y + "px" });
    K.svg("path", { d, fill: "none", stroke: color, "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round",
      transform: `scale(${size / 24})`, "vector-effect": "non-scaling-stroke" }, sv.svg);
    return sv.box;
  };
  const MIC = "M12 3.5a3 3 0 0 1 3 3V11a3 3 0 0 1-6 0V6.5a3 3 0 0 1 3-3zM5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21";
  const MUTE = MIC + "M4 4l16 16";
  const CAM = "M3 7h12v10H3zM15 10.5l6-3.5v10l-6-3.5";
  const SCREEN = "M3 5h18v12H3zM8 21h8M12 17v4";
  const DOTS = "M5 12h.01M12 12h.01M19 12h.01";

  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "960px 500px" }, root);
  const cols = n <= 1 ? 1 : n <= 4 ? 2 : 3, rows = Math.ceil(n / cols), gap = 18;
  const top = title ? 120 : 80, areaW = 1680, areaH = 880 - top;
  const tw = Math.min((areaW - (cols - 1) * gap) / cols, ((areaH - (rows - 1) * gap) / rows) * 16 / 9), th = tw * 9 / 16;
  const gx = (1920 - (cols * tw + (cols - 1) * gap)) / 2, gy = top + (areaH - (rows * th + (rows - 1) * gap)) / 2;
  let titleEl = null;
  if (title) titleEl = UI.label(cam, fit1(title.toUpperCase(), 22, UI.F.bold, 1500), 120, 56, { size: 22, color: T.ink2 });
  const tiles = people.map((p, i) => {
    const r = Math.floor(i / cols), inRow = Math.min(cols, n - r * cols), c = i % cols;
    const x = gx + (cols - inRow) * (tw + gap) / 2 + c * (tw + gap), y = gy + r * (th + gap);
    const tile = UI.el({ left: x + "px", top: y + "px", width: tw + "px", height: th + "px", borderRadius: T.r.lg + "px", overflow: "hidden",
      background: `linear-gradient(160deg, ${T.raised}, rgba(255,255,255,0)), ${T.surfaceSolid}`, boxShadow: T.shadowSoft }, cam);
    const src = (P.images || [])[i];
    if (src) {
      const img = UI.el({ left: "0px", top: "0px", width: tw + "px", height: th + "px" }, tile, "img");
      img.src = src; img.style.objectFit = "cover"; img.style.objectPosition = "50% 25%";   // faces sit high in a frame
    } else {
      const d = Math.round(th * 0.34);
      const a = UI.el({ left: (tw - d) / 2 + "px", top: (th - d) / 2 - th * 0.03 + "px", width: d + "px", height: d + "px", borderRadius: "50%", background: T.raised,
        border: `1px solid ${T.line}`, boxSizing: "border-box" }, tile);
      UI.text(a, initials(p.name), { left: "0px", top: "0px", width: (d - 2) + "px", lineHeight: (d - 2) + "px", textAlign: "center", fontSize: Math.round(d * 0.36) + "px", color: T.ink2 });
    }
    const fs = Math.round(Math.max(18, Math.min(24, th * 0.075))), nh = Math.round(fs * 1.8);
    const nameW = Math.min(tw - 32 - (p.muted ? 34 : 0) - 32, UI.measure(p.name, fs, UI.F.bold));
    const chip = UI.el({ left: "16px", top: (th - 16 - nh) + "px", width: (nameW + 32 + (p.muted ? 34 : 0)) + "px", height: nh + "px", borderRadius: T.r.sm + "px",
      background: "rgba(11,12,14,.62)" }, tile);
    let cx = 16;
    if (p.muted) { ico(chip, MUTE, 12, (nh - 22) / 2, 22, T.ink2); cx = 46; }
    UI.text(chip, fit1(p.name, fs, UI.F.bold, nameW + 1), { left: cx + "px", top: "0px", lineHeight: nh + "px", fontSize: fs + "px", color: T.ink });
    const ring = UI.el({ left: x + "px", top: y + "px", width: tw + "px", height: th + "px", borderRadius: T.r.lg + "px", boxSizing: "border-box",
      border: `4px solid ${T.accent}`, opacity: 0 }, cam);
    return { tile, ring };
  });
  /* control bar: neutral round keys */
  const keys = [MIC, CAM, SCREEN, DOTS], kd = 64, kg = 18, barW = keys.length * kd + (keys.length - 1) * kg + 40;
  const bar = UI.panel(cam, (1920 - barW) / 2, 940, barW, kd + 24, { r: (kd + 24) / 2 });
  keys.forEach((d, i) => {
    const k = UI.el({ left: (20 + i * (kd + kg)) + "px", top: "12px", width: kd + "px", height: kd + "px", borderRadius: "50%", background: T.raised, border: `1px solid ${T.line2}`, boxSizing: "border-box" }, bar);
    ico(k, d, (kd - 28) / 2 - 1, (kd - 28) / 2 - 1, 28, T.ink2);
  });

  /* choreography: tiles cascade in, the bar rises, the speaker ring moves on the beats */
  if (titleEl) UI.enter(tl, titleEl, t.inAt + 0.05, "mask", { d: 0.5 });
  tiles.forEach((o, i) => UI.enter(tl, o.tile, t.inAt + 0.05 + i * 0.07, "scale", { d: 0.6, from: 0.95 }));
  UI.enter(tl, bar, t.inAt + 0.25, "rise", { d: 0.55, dy: 20 });
  const bt = UI.beats(act.length, t.imp, t.exitAt - 0.5);
  act.forEach((idx, k) => {
    const o = tiles[idx]; if (!o) return;
    tl.fromTo(o.ring, { opacity: 0, scale: 1.015 }, { opacity: 1, scale: 1, duration: 0.3, ease: "power3.out", immediateRender: false }, bt[k]);
    if (k + 1 < act.length && act[k + 1] !== idx) tl.to(o.ring, { opacity: 0, duration: 0.25, ease: "power2.out" }, bt[k + 1]);
  });
  tiles.forEach((o) => tl.set(o.ring, { opacity: 0 }, 0));
  tl.fromTo(cam, { scale: 1 }, { scale: 1.025, duration: Math.max(0.5, t.exitAt - t.inAt), ease: "sine.inOut", immediateRender: false }, t.inAt);
  tl.to(cam, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
