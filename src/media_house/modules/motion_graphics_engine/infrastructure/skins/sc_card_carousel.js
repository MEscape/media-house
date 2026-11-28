/* sc_card_carousel: several supplied pictures as cards on a turning carousel, full screen.
   Spec + 2..8 images: {items: [{label, sub?}], title?, eyebrow?, beats?}
   Cards stand on a faux-3D ring (depth from scale, a perspective turn, dimming and stacking; no
   real 3D needed).  The ring turns so that item i faces the camera at beats[i]; the front card's
   label plate is lit, the others recede.  Pictures are fitted whole onto a light card (white
   packshot backgrounds blend in).  Items beyond the pictures show a text card. */
SKINS.sc_card_carousel = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const ell = (s, size, fam, w) => { let x = String(s); if (UI.measure(x, size, fam) <= w) return x; while (x.length > 1 && UI.measure(x + "…", size, fam) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; };
  const imgs = P.images || [];
  let items = (Array.isArray(S.items) ? S.items : []).map((o) => (o && typeof o === "object" ? o : { label: String(o == null ? "" : o) }));
  while (items.length < imgs.length) items.push({ label: "" });
  items = items.slice(0, 8);
  const n = Math.max(1, items.length);
  const root = UI.full().g;
  UI.ground(tl, root, { exit: t.ex });
  const head = [];
  if (has(S.eyebrow)) head.push(UI.label(root, String(S.eyebrow), 136, 84, { size: 22, color: T.accent }));
  if (has(S.title)) {
    const tt = String(S.title).trim(), ts = UI.fitSize(tt, 1648, 52, 30, UI.F.bold);
    head.push(UI.text(root, ell(tt, ts, UI.F.bold, 1648), { left: "136px", top: (has(S.eyebrow) ? 120 : 92) + "px", fontSize: ts + "px", letterSpacing: "-0.01em" }));
  }
  const CW = 460, CH = 600, picH = 452, cy = head.length ? 600 : 560;
  const stage = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px" }, root);
  /* floor shadow under the front card */
  UI.el({ left: (960 - 360) + "px", top: (cy + CH / 2 - 10) + "px", width: "720px", height: "60px", borderRadius: "50%",
    background: "radial-gradient(ellipse at 50% 50%, rgba(0,0,0,.55), rgba(0,0,0,0) 70%)" }, stage);
  const cards = items.map((it, i) => {
    const c = UI.el({ left: (960 - CW / 2) + "px", top: (cy - CH / 2) + "px", width: CW + "px", height: CH + "px", borderRadius: T.r.xl + "px",
      background: L.card, boxShadow: T.shadow, overflow: "hidden", transformOrigin: "50% 50%" }, stage);
    if (imgs[i]) {
      const im = UI.el({ left: "28px", top: "28px", width: (CW - 56) + "px", height: (picH - 40) + "px" }, c, "img");
      im.style.objectFit = "contain"; im.src = imgs[i];
    }
    const plate = UI.el({ left: "0px", top: (imgs[i] ? picH : 0) + "px", width: CW + "px", height: (CH - (imgs[i] ? picH : 0)) + "px", background: T.surfaceSolid }, c);
    const ph = CH - (imgs[i] ? picH : 0), lt = String(it.label || "").trim(), sub = has(it.sub) ? String(it.sub).trim() : "";
    const ls = UI.fitSize(lt, CW - 56, imgs[i] ? 34 : 44, 20, UI.F.bold), ss = sub ? UI.fitSize(sub, CW - 56, 22, 15, UI.F.regular) : 0;
    const blk = Math.round(ls * 1.2) + (sub ? Math.round(ss * 1.5) + 4 : 0), y0 = (ph - blk) / 2;
    UI.text(plate, ell(lt, ls, UI.F.bold, CW - 56), { left: "28px", top: y0 + "px", fontSize: ls + "px", letterSpacing: "-0.01em" });
    if (sub) UI.text(plate, ell(sub, ss, UI.F.regular, CW - 56), { left: "28px", top: (y0 + Math.round(ls * 1.2) + 4) + "px", fontSize: ss + "px", fontFamily: UI.F.regular, color: T.ink2 });
    const bar = UI.el({ left: "0px", top: "0px", width: CW + "px", height: "4px", background: T.accent, opacity: 0 }, plate);
    const veil = UI.el({ left: "0px", top: "0px", width: CW + "px", height: CH + "px", background: "#000", opacity: 0 }, c);
    return { c, bar, veil };
  });
  /* ring geometry: a = the item facing the camera (fractional while turning) */
  const ring = { a: -0.7, open: 0 };
  const step = (2 * Math.PI) / Math.max(n, 6), RX = 600;
  const render = () => {
    cards.forEach((k, i) => {
      const th = (i - ring.a) * step, depth = Math.cos(th), side = Math.sin(th);
      const front = Math.max(0, 1 - Math.abs(i - ring.a));
      const sc = (0.45 + 0.55 * Math.pow((depth + 1) / 2, 2)) * (0.92 + 0.08 * ring.open);
      k.c.style.transform = `translateX(${side * RX * ring.open}px) perspective(1600px) rotateY(${(-th * 180 / Math.PI) * 0.55}deg) scale(${sc})`;
      k.c.style.zIndex = String(Math.round(depth * 100) + 200);
      k.c.style.opacity = String(Math.max(0, Math.min(1, (depth + 0.55) * 1.6)) * ring.open);
      k.veil.style.opacity = String(Math.min(0.62, (1 - depth) * 0.45) * (1 - front * 0.6));
      k.bar.style.opacity = String(front);
    });
  };
  render();
  /* choreography: the ring opens, then turns to each item on its beat */
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + i * 0.07, "rise", { d: 0.55, dy: 12 }));
  tl.to(ring, { open: 1, duration: 0.8, ease: "expo.out", onUpdate: render }, t.inAt);
  tl.to(ring, { a: 0, duration: 0.9, ease: "power3.out", onUpdate: render }, t.inAt);
  const bt = UI.beats(n, Math.max(t.imp + 0.2, t.inAt + 1.0), t.exitAt - 0.5);
  for (let i = 1; i < n; i++) {
    bt[i] = Math.max(bt[i], bt[i - 1] + 0.5);
    const d = Math.min(0.8, bt[i] - bt[i - 1] - 0.1);
    tl.to(ring, { a: i, duration: d, ease: "power2.inOut", onUpdate: render }, bt[i] - d);
  }
  tl.to(stage, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
  head.forEach((h) => UI.leave(tl, h));
};
