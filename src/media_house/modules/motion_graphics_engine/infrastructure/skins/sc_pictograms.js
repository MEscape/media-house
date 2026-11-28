/* sc_pictograms: clean line pictograms that draw themselves. Spec:
   {items: [{icon, label?} | icon], title?, beats?}
   icon: rocket, battery, fountain, calendar, cart, tag, truck, warning, check, cross, clock, store,
   box, euro, percent, star, shield, user, volume, flame, pin, bolt, home, globe, lock, search, info,
   plus, arrow (German aliases: rakete, batterie, fontäne, kalender, preis, lieferung, achtung, ...).
   One item: a single emphasis icon in a ring (icon pop).  2-3 items: rows of icon tiles with
   labels.  4-6 items: a two-column grid.  Each icon draws its strokes on its beat, then makes one
   small move of its own (a rocket lifts, a truck rolls) and holds. */
SKINS.sc_pictograms = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const ICON = {   // 24 grid, stroke 2, outlines only
    rocket: "M12 2.8c2.7 2.1 4 5.2 4 9.2v4.5H8V12c0-4 1.3-7.1 4-9.2zM12 10.6a1.6 1.6 0 1 0 0-3.2 1.6 1.6 0 0 0 0 3.2zM8 13.2 5.2 16v3.6L8 18M16 13.2l2.8 2.8v3.6L16 18M10.6 18.8 12 21.5l1.4-2.7",
    battery: "M4 9h16v11H4zM4 13.5h16M6.5 9V4.5h3V9M10.5 9V4.5h3V9M14.5 9V4.5h3V9",
    fountain: "M8.5 20.5h7l-1.6-8h-3.8zM12 12.5V3.5M12 9.5C10 8 8.6 6 8 3.8M12 9.5c2-1.5 3.4-3.5 4-5.7M12 11c-1.8-.4-3.4-1.4-4.6-3M12 11c1.8-.4 3.4-1.4 4.6-3",
    calendar: "M4 6h16v14H4zM4 10h16M8 3.5v4M16 3.5v4",
    cart: "M3 4h2l2.4 10.2a2 2 0 0 0 2 1.6h7.7a2 2 0 0 0 2-1.5L21 8H6.2M10 20.5a1 1 0 1 0 0-.1M17 20.5a1 1 0 1 0 0-.1",
    tag: "M3.5 12.4V4.5h7.9l9.1 9.1-7.9 7.9zM8 9.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3z",
    truck: "M2 6h11v10H2zM13 9h4.5l3.5 3.5V16h-8M6 19a1.8 1.8 0 1 0 0-.1M17 19a1.8 1.8 0 1 0 0-.1",
    warning: "M12 3.8 21 19.5H3zM12 10v4.5M12 17v.1",
    check: "M4.5 12.5l5 5 10-11",
    cross: "M6.5 6.5l11 11M17.5 6.5l-11 11",
    clock: "M12 21a8.5 8.5 0 1 1 0-17 8.5 8.5 0 0 1 0 17zM12 8v4.5l3 2",
    store: "M3.5 9.5 5.2 4.5h13.6l1.7 5M3.5 9.5h17M5 9.5V20h14V9.5M10 20v-5.5h4V20",
    box: "M3.5 7.5 12 3.5l8.5 4v9L12 20.5l-8.5-4zM3.5 7.5 12 11.5l8.5-4M12 11.5v9",
    euro: "M17 6.6A6.5 6.5 0 1 0 17 17.4M5 10.5h8.5M5 13.5h8.5",
    percent: "M6 18 18 6M7.5 9.5a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM16.5 18.5a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
    star: "M12 3.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z",
    shield: "M12 3.2 19 6v5.6c0 4.3-2.9 7.7-7 9.2-4.1-1.5-7-4.9-7-9.2V6zM9 12l2.2 2.2 4-4.2",
    user: "M12 11.5a3.6 3.6 0 1 0 0-7.2 3.6 3.6 0 0 0 0 7.2zM4.8 20.2c.9-3.8 3.7-5.7 7.2-5.7s6.3 1.9 7.2 5.7",
    volume: "M4 9.5h3.5L12 5.5v13l-4.5-4H4zM15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a7.8 7.8 0 0 1 0 11",
    flame: "M12 21c-3.6 0-6-2.4-6-5.6 0-3.4 2.6-5 3.2-8.4 2 1.2 2.8 3 2.8 4.4.8-.8 1.4-2 1.4-3.6 2.6 1.8 4.6 4.6 4.6 7.6 0 3.2-2.4 5.6-6 5.6z",
    pin: "M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11zM12 12.2a2.2 2.2 0 1 0 0-4.4 2.2 2.2 0 0 0 0 4.4z",
    bolt: "M13 2.5 5 13.5h6l-1 8 8-11h-6z",
    home: "M3.5 11 12 4l8.5 7M6 9.5V20h12V9.5",
    globe: "M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18zM3 12h18M12 3c3 3.2 3 14.8 0 18M12 3c-3 3.2-3 14.8 0 18",
    lock: "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3",
    search: "M10.5 18a7.5 7.5 0 1 1 0-15 7.5 7.5 0 0 1 0 15zM16 16l5 5",
    info: "M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18zM12 11v6M12 7.5v.1",
    plus: "M12 5v14M5 12h14",
    arrow: "M4 12h15M14 7l5 5-5 5",
  };
  const ALIAS = { rakete: "rocket", batterie: "battery", fontäne: "fountain", fontaene: "fountain", kalender: "calendar", datum: "calendar",
    warenkorb: "cart", einkauf: "cart", preis: "tag", price: "tag", lieferung: "truck", lkw: "truck", delivery: "truck", achtung: "warning",
    warnung: "warning", haken: "check", ok: "check", kreuz: "cross", x: "cross", nein: "cross", uhr: "clock", zeit: "clock", laden: "store",
    filiale: "store", shop: "store", paket: "box", parcel: "box", geld: "euro", rabatt: "percent", sicherheit: "shield", person: "user",
    kunde: "user", laut: "volume", sound: "volume", feuer: "flame", fire: "flame", ort: "pin", standort: "pin" };
  /* the icon's own small move after it is drawn (px in its own size of 24) */
  const MOVE = { rocket: [0, -1.2], truck: [1.2, 0], cart: [1, 0], arrow: [1.2, 0], flame: [0, -0.6], fountain: [0, -0.6] };
  const key = (s) => { const k = String(s == null ? "" : s).trim().toLowerCase(); return ICON[k] ? k : (ALIAS[k] || "info"); };
  const items = (S.items || []).map((it) => (it && typeof it === "object" ? { icon: key(it.icon), label: String(it.label == null ? "" : it.label).trim() }
    : { icon: key(it), label: "" })).slice(0, 6);
  const n = items.length;
  const title = S.title ? String(S.title).trim() : "";
  const wrap = (s, size, fam, w, maxLines) => {
    const out = []; let cur = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = cur ? cur + " " + wd : wd;
      if (cur && UI.measure(nx, size, fam) > w) { out.push(cur); cur = wd; } else cur = nx;
    }
    if (cur) out.push(cur);
    if (out.length > maxLines) { let l = out.slice(maxLines - 1).join(" "); while (l.length > 1 && UI.measure(l + "…", size, fam) > w) l = l.slice(0, -1).trimEnd(); out.splice(maxLines - 1, out.length, l + "…"); }
    return out.map((l) => { while (l.length > 1 && UI.measure(l, size, fam) > w) l = l.slice(0, -2) + "…"; return l; });
  };
  const setType = (s, w, max, min, maxLines) => {   // largest size that fits maxLines lines
    let size = max;
    const fits = (z) => wrap(s, z, UI.F.bold, w, 99).length <= maxLines && !String(s).split(/\s+/).some((wd) => UI.measure(wd, z, UI.F.bold) > w);
    while (size > min && !fits(size)) size -= 1;
    return { size, lines: s ? wrap(s, size, UI.F.bold, w, maxLines) : [] };
  };
  /* draw one icon: a 24-grid svg at px size; each subpath its own stroke so it draws in order */
  const draw = (parent, name, x, y, size, color) => {
    const box = UI.el({ left: x + "px", top: y + "px", width: size + "px", height: size + "px" }, parent);
    const sv = K.svg("svg", { width: size, height: size, viewBox: "0 0 24 24", overflow: "visible" }, box);
    const paths = ICON[name].split(/(?=M)/).map((d) => K.svg("path", { d, fill: "none", stroke: color, "stroke-width": size >= 100 ? 1.5 : size >= 60 ? 1.7 : 2,
      "stroke-linecap": "round", "stroke-linejoin": "round", pathLength: 1, "stroke-dasharray": "1 2", "stroke-dashoffset": 1 }, sv));
    return { box, paths, name, size };
  };

  const W = 560, pad = 32, headH = title ? 68 : 0;
  const tLab = title.length > 34 ? title.slice(0, 33).trimEnd() + "…" : title;
  let H, card, icons = [], blocks = [];
  if (n <= 1) {                                    /* a single emphasis icon in a ring */
    const it = items[0] || { icon: "info", label: "" };
    const lt = setType(it.label, W - pad * 2, 44, 24, 2), llh = Math.round(lt.size * 1.18);
    const D = 216;
    H = headH + 40 + D + (lt.lines.length ? 32 + lt.lines.length * llh : 0) + 40;
    const R = UI.room(W, H); card = UI.panel(R.g, 0, 0, W, H);
    const cx = W / 2, cy = headH + 40 + D / 2;
    const disc = UI.el({ left: (cx - D / 2) + "px", top: (cy - D / 2) + "px", width: D + "px", height: D + "px", borderRadius: "50%", background: T.raised }, card);
    const rs = K.svg("svg", { width: D, height: D, viewBox: `0 0 ${D} ${D}` }, disc);
    const ringEl = K.svg("circle", { cx: D / 2, cy: D / 2, r: D / 2 - 2, fill: "none", stroke: T.accent, "stroke-width": 2, pathLength: 1, "stroke-dasharray": "1 2",
      "stroke-dashoffset": 1, transform: `rotate(-90 ${D / 2} ${D / 2})` }, rs);
    icons.push(draw(card, it.icon, cx - 56, cy - 56, 112, T.accent));
    blocks.push({ el: disc, ring: ringEl });
    const ly = headH + 40 + D + 32;
    const lab = lt.lines.map((l, k) => UI.text(card, l, { left: pad + "px", width: (W - pad * 2) + "px", textAlign: "center", top: (ly + k * llh) + "px",
      fontSize: lt.size + "px", lineHeight: llh + "px" }));
    blocks[0].labels = lab;
  } else if (n <= 3) {                             /* rows: tile + label */
    const TS = 104, gap = 16, lx = pad + TS + 24, lw = W - lx - pad;
    H = headH + (headH ? 8 : pad) + n * TS + (n - 1) * gap + pad;
    const R = UI.room(W, H); card = UI.panel(R.g, 0, 0, W, H);
    items.forEach((it, i) => {
      const y = headH + (headH ? 8 : pad) + i * (TS + gap);
      const row = UI.el({ left: "0px", top: y + "px", width: W + "px", height: TS + "px" }, card);
      UI.el({ left: pad + "px", top: "0px", width: TS + "px", height: TS + "px", borderRadius: T.r.lg + "px", background: T.raised, border: `1px solid ${T.line2}`, boxSizing: "border-box" }, row);
      icons.push(draw(row, it.icon, pad + (TS - 60) / 2, (TS - 60) / 2, 60, T.accent));
      const lt = setType(it.label, lw, 32, 20, 2), llh = Math.round(lt.size * 1.2);
      lt.lines.forEach((l, k) => UI.text(row, l, { left: lx + "px", top: ((TS - lt.lines.length * llh) / 2 + k * llh) + "px", fontSize: lt.size + "px", lineHeight: llh + "px" }));
      blocks.push({ el: row });
    });
  } else {                                         /* two-column grid of tiles */
    const gap = 16, cw = (W - pad * 2 - gap) / 2, IS = 64;
    const lts = items.map((it) => setType(it.label, cw - 32, 24, 16, 2));
    const ls = Math.min(...lts.map((l) => l.size)), llh = Math.round(ls * 1.2);
    const lines = items.map((it) => wrap(it.label, ls, UI.F.bold, cw - 32, 2));
    const nl = Math.max(0, ...lines.map((l) => l.length)), ch = nl ? 28 + IS + 16 + nl * llh + 24 : 28 + IS + 28;
    const nr = Math.ceil(n / 2);
    H = headH + (headH ? 8 : pad) + nr * ch + (nr - 1) * gap + pad;
    const R = UI.room(W, H); card = UI.panel(R.g, 0, 0, W, H);
    items.forEach((it, i) => {
      const x = pad + (i % 2) * (cw + gap), y = headH + (headH ? 8 : pad) + Math.floor(i / 2) * (ch + gap);
      const tile = UI.el({ left: x + "px", top: y + "px", width: cw + "px", height: ch + "px", borderRadius: T.r.lg + "px", background: T.raised,
        border: `1px solid ${T.line2}`, boxSizing: "border-box" }, card);
      icons.push(draw(tile, it.icon, (cw - IS) / 2, 28, IS, T.accent));
      lines[i].forEach((l, k) => UI.text(tile, l, { left: "16px", width: (cw - 32) + "px", textAlign: "center", top: (28 + IS + 16 + k * llh) + "px",
        fontSize: ls + "px", lineHeight: llh + "px" }));
      blocks.push({ el: tile });
    });
  }
  const lab = tLab ? UI.label(card, tLab, pad, 28, { size: 20, color: T.ink2, w: W - pad * 2 }) : null;

  /* choreography: card rises; each block appears on its beat and its icon draws stroke by stroke */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  if (lab) UI.enter(tl, lab, t.inAt + 0.1, "mask", { d: 0.5 });
  const first = Math.max(t.imp - 0.2, t.inAt + 0.2);   // without spoken beats: a quick stagger, no half-empty card
  const at = UI.beats(Math.max(1, n), first, (S.beats || []).length ? t.exitAt - 1.0 : Math.min(t.exitAt - 1.0, first + 0.3 * (n - 1)));
  icons.forEach((ic, i) => {
    const b = at[i], B = blocks[i];
    if (n <= 1) {
      tl.fromTo(B.el, { opacity: 0, scale: 0.86 }, { opacity: 1, scale: 1, duration: 0.55, ease: "back.out(1.3)", immediateRender: false }, b);
      tl.set(B.el, { opacity: 0 }, 0);
      tl.fromTo(B.ring, { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: 0.8, ease: "power2.inOut", immediateRender: false }, b + 0.1);
      (B.labels || []).forEach((e, k) => UI.enter(tl, e, b + 0.35 + k * 0.08, "rise", { d: 0.5, dy: 10 }));
    } else {
      UI.enter(tl, B.el, b, "rise", { d: 0.5, dy: 14 });
    }
    const per = 0.55 / ic.paths.length;
    ic.paths.forEach((p, k) => tl.fromTo(p, { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: Math.max(0.25, per * 2), ease: "power2.out", immediateRender: false }, b + 0.12 + k * per));
    const mv = MOVE[ic.name] || [0, -0.5], s = ic.size / 24, done = b + 0.12 + 0.55 + 0.2;
    if (t.exitAt - done > 0.4) tl.to(ic.box, { x: mv[0] * s * 1.5, y: mv[1] * s * 1.5, duration: Math.min(1.4, t.exitAt - done), ease: "sine.inOut" }, done);
  });
  UI.drift(tl, card, t.imp + 0.6, t.exitAt);
  UI.leave(tl, card);
};
