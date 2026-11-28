/* sc_evidence_board: pictures pinned to a board, strings between the related ones, full screen.
   Spec + 0..6 images: {items: [{label, sub?}], links?: [[a, b], ..], title?, beats?}
   Clean investigation board (the dark ground, no cork texture): each item is a photo print
   (white border, label strip) or, past the pictures, a paper card with its label; a pin holds
   it at a small fixed tilt.  links: pairs of item indices (0-based); each link draws an accent
   string between the two pins with a slight sag, one after the other on the beats.  Items land
   first, staggered.  Layout by count: 1-3 in a row, 4-6 in two staggered rows. */
SKINS.sc_evidence_board = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const ell = (s, size, fam, w) => { let x = String(s); if (UI.measure(x, size, fam) <= w) return x; while (x.length > 1 && UI.measure(x + "…", size, fam) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; };
  const imgs = P.images || [];
  let items = (Array.isArray(S.items) ? S.items : []).map((o) => (o && typeof o === "object" ? o : { label: String(o == null ? "" : o) }));
  while (items.length < imgs.length) items.push({ label: "" });
  items = items.slice(0, 6);
  const n = items.length;
  const links = (Array.isArray(S.links) ? S.links : []).filter((l) => Array.isArray(l) && l.length >= 2)
    .map((l) => [Number(l[0]), Number(l[1])]).filter(([a, b]) => a >= 0 && b >= 0 && a < n && b < n && a !== b).slice(0, 8);
  const root = UI.full().g;
  UI.ground(tl, root, { exit: t.ex });
  let title = null;
  if (has(S.title)) {
    const tt = String(S.title).trim(), ts = UI.fitSize(tt.toUpperCase(), 1500, 24, 16, UI.F.bold, 0.14);
    title = [UI.el({ left: "136px", top: (78 + ts * 0.6) + "px", width: "32px", height: "3px", background: T.accent }, root), UI.label(root, tt, 184, 78, { size: ts, color: T.ink })];
  }
  /* slots: centres in a 1920x1080 design, rows staggered */
  const rows = n <= 3 ? [n] : [Math.ceil(n / 2), Math.floor(n / 2)];
  const CW = n <= 3 ? 420 : 340, PH = n <= 3 ? 330 : 240, strip = 76, CH = PH + strip + 18;
  const slots = [];
  rows.forEach((k, r) => {
    const y = rows.length === 1 ? 580 : (r === 0 ? 400 : 790);
    const span = Math.min(1640, k * (CW + 140)), x0 = 960 - span / 2 + span / k / 2 + (rows.length > 1 ? (r ? 70 : -70) : 0);
    for (let j = 0; j < k; j++) slots.push([x0 + j * (span / k), y + ((j % 2) ? 24 : -16)]);
  });
  const tilts = [-3, 2.5, -1.5, 3, -2.5, 1.5];
  const board = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px" }, root);
  const sv = K.svgBox(1920, 1080, board, {});
  const cards = items.map((it, i) => {
    const [cx, cy] = slots[i], img = !!imgs[i];
    const c = UI.el({ left: (cx - CW / 2) + "px", top: (cy - CH / 2) + "px", width: CW + "px", height: CH + "px", background: L.card, borderRadius: "3px",
      boxShadow: "0 20px 36px rgba(0,0,0,.5), 0 3px 6px rgba(0,0,0,.3)", transformOrigin: "50% 8%" }, board);
    const pad = 14, lt = String(it.label || "").trim(), sub = has(it.sub) ? String(it.sub).trim() : "";
    if (img) {
      const im = UI.el({ left: pad + "px", top: pad + "px", width: (CW - pad * 2) + "px", height: PH + "px" }, c, "img");
      im.style.objectFit = "cover"; im.src = imgs[i];
    }
    const ty = img ? pad + PH + 12 : 0, area = img ? strip : CH;
    const ls = UI.fitSize(lt, CW - 40, img ? 26 : 38, 16, UI.F.bold), ss = sub ? UI.fitSize(sub, CW - 40, img ? 18 : 22, 13, UI.F.regular) : 0;
    const blk = Math.round(ls * 1.2) + (sub ? Math.round(ss * 1.4) : 0), y0 = ty + (area - blk) / 2;
    UI.text(c, ell(lt, ls, UI.F.bold, CW - 40), { left: "20px", top: y0 + "px", width: (CW - 40) + "px", textAlign: "center", fontSize: ls + "px", color: L.ink });
    if (sub) UI.text(c, ell(sub, ss, UI.F.regular, CW - 40), { left: "20px", top: (y0 + Math.round(ls * 1.2)) + "px", width: (CW - 40) + "px", textAlign: "center", fontSize: ss + "px", fontFamily: UI.F.regular, color: L.ink2 });
    /* the pin, in board space (strings attach to it) */
    const pin = UI.el({ left: (cx - 11) + "px", top: (cy - CH / 2 + 4) + "px", width: "22px", height: "22px", borderRadius: "50%",
      background: `radial-gradient(circle at 35% 30%, ${T.ink} 0, ${T.accent} 38%, ${T.accent} 70%)`, boxShadow: "0 4px 6px rgba(0,0,0,.45)" }, board);
    return { c, pin, x: cx, y: cy - CH / 2 + 15, tilt: tilts[i % tilts.length] };
  });
  /* strings live above the cards, below the pins */
  board.appendChild(sv.box); cards.forEach((k) => board.appendChild(k.pin));
  const strs = links.map(([a, b]) => {
    const A = cards[a], B = cards[b], mx = (A.x + B.x) / 2, my = (A.y + B.y) / 2 + Math.min(70, Math.hypot(B.x - A.x, B.y - A.y) * 0.08);
    const p = K.svg("path", { d: `M${A.x} ${A.y} Q ${mx} ${my} ${B.x} ${B.y}`, fill: "none", stroke: T.accent, "stroke-width": 3, "stroke-linecap": "round",
      style: "filter: drop-shadow(0 3px 3px rgba(0,0,0,.45))" }, sv.svg);
    const len = Math.hypot(B.x - A.x, B.y - A.y) * 1.08 + 20;
    p.setAttribute("stroke-dasharray", len); p.setAttribute("stroke-dashoffset", len);
    return p;
  });
  /* choreography */
  if (title) title.forEach((e, i) => UI.enter(tl, e, t.inAt + i * 0.06, i ? "rise" : "mask", { d: 0.5, dy: 8 }));
  cards.forEach((k, i) => {
    const at = t.inAt + 0.1 + i * 0.12;
    tl.set(k.c, { opacity: 0, rotation: k.tilt }, 0);
    tl.fromTo(k.c, { opacity: 0, y: -24, scale: 1.05, rotation: k.tilt * 2 }, { opacity: 1, y: 0, scale: 1, rotation: k.tilt, duration: 0.55, ease: "expo.out", immediateRender: false }, at);
    tl.set(k.pin, { opacity: 0 }, 0);
    tl.fromTo(k.pin, { opacity: 0, scale: 1.4 }, { opacity: 1, scale: 1, duration: 0.3, ease: "expo.out", immediateRender: false }, at + 0.25);
  });
  const first = Math.max(t.imp + 0.3, t.inAt + 0.4 + n * 0.12);
  const bt = UI.beats(strs.length, first, t.exitAt - 0.7);
  strs.forEach((p, i) => tl.to(p, { attr: { "stroke-dashoffset": 0 }, duration: 0.6, ease: "power2.inOut" }, (S.beats || []).length ? bt[i] : first + i * 0.35));
  tl.to(board, { opacity: 0, y: -10, duration: t.ex, ease: "power2.in" }, t.exitAt);
  if (title) title.forEach((e) => UI.leave(tl, e));
};
