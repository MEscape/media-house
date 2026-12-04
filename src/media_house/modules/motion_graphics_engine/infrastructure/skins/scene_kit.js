/* scene_kit: the clean-professional design system every scene part (sc_*.js) is built from.
   Editorial / product-UI motion: strict 8 px grid, real type hierarchy (Poppins as the geometric
   information face), one accent per scene, hairlines, soft believable depth, expo-out and
   critically damped motion (overshoot <= 3-4 %, "punch" <= 8 % only for stamps).  No outlines,
   no wobble, no halftone, no comic faces.  Deterministic: no random source, no clock.
   Everything a part needs about the content comes from P.content.scene (the spec). */
const UI = (() => {
  const C = P.colors || {};
  const T = {                                       // design tokens
    ink: "#FFFFFF", ink2: "rgba(255,255,255,.72)", ink3: "rgba(255,255,255,.48)", ink4: "rgba(255,255,255,.28)",
    surface: "rgba(16,17,20,.86)", surfaceSolid: "#121317", raised: "rgba(255,255,255,.06)", line: "rgba(255,255,255,.14)",
    line2: "rgba(255,255,255,.08)", accent: C.yellow || "#F4DE19", red: C.red || "#C4131A", good: "#3DDC84",
    shadow: "0 18px 48px rgba(0,0,0,.42), 0 2px 6px rgba(0,0,0,.30)",
    shadowSoft: "0 10px 28px rgba(0,0,0,.32)",
    r: { sm: 6, md: 10, lg: 14, xl: 20 },
    g: 8,                                             // grid unit
  };
  /* light surfaces (UI simulations: search field, browser, shop) */
  const L = { bg: "#F4F5F7", card: "#FFFFFF", ink: "#15171C", ink2: "#5B606B", ink3: "#9AA0AA", line: "#E3E5EA", focus: "#2F6BFF" };

  const fam = (role) => `'${(P.fontFamily || {})[(P.fonts || {})[role]] || "sans-serif"}'`;
  const F = { bold: fam("text"), black: fam("body"), regular: fam("regular") };
  const spec = (P.content && P.content.scene) || {};

  /* ---------- time ---------- */
  /* t: entry ends at P.impact (fully in when the word is spoken); exit leaves before the end. */
  function time(minExit) {
    const d = P.duration, ex = Math.min(Math.max(minExit || 0.35, 0.22), d * 0.25);
    const imp = Math.min(Math.max(P.impact || 0.3, 0.12), d * 0.45);
    return { d, ex, exitAt: d - ex, imp, inAt: Math.max(0, imp - 0.42) };
  }
  /* the local seconds of the spoken beats (spec.beats), each clamped inside the hold */
  function beats(n, first, last) {
    const t = time(), b = (spec.beats || []).map(Number).filter((x) => isFinite(x));
    const lo = first == null ? t.imp : first, hi = last == null ? t.exitAt - 0.5 : last;
    const out = [];
    for (let i = 0; i < n; i++) {
      const v = i < b.length ? b[i] : lo + (hi - lo) * (n <= 1 ? 0 : i / (n - 1));
      out.push(Math.min(Math.max(v, lo), Math.max(lo, hi)));
    }
    return out;
  }

  /* ---------- elements ---------- */
  function el(css, parent, tag) {
    const d = document.createElement(tag || "div"); d.className = "abs";
    Object.assign(d.style, css || {}); (parent || K.stage).appendChild(d); return d;
  }
  function text(parent, s, css) {
    const d = el(Object.assign({ whiteSpace: "nowrap", fontFamily: F.bold, color: T.ink, lineHeight: "1.15" }, css || {}), parent);
    d.textContent = s == null ? "" : String(s); return d;
  }
  /* measure a text's width in px for a font/size (layout without overflow) */
  const cvs = document.createElement("canvas").getContext("2d");
  function measure(s, size, weightFamily, spacingEm) {
    cvs.font = `${size}px ${weightFamily || F.bold}`;
    const w = cvs.measureText(String(s)).width;
    return w + (spacingEm ? spacingEm * size * String(s).length : 0);
  }
  /* largest font size (<= max) at which s fits width w */
  function fitSize(s, w, max, min, fam2, spacingEm) {
    let size = max;
    while (size > (min || 10) && measure(s, size, fam2, spacingEm) > w) size -= 1;
    return size;
  }
  /* a panel: dark glass surface with hairline + depth (no outline) */
  function panel(parent, x, y, w, h, o) {
    o = o || {};
    return el({ left: x + "px", top: y + "px", width: w + "px", height: h + "px", boxSizing: "border-box",
      borderRadius: (o.r != null ? o.r : T.r.lg) + "px", background: o.bg || T.surface,
      border: o.border === false ? "none" : `1px solid ${o.line || T.line}`, boxShadow: o.shadow === false ? "none" : (o.shadow || T.shadow),
      overflow: o.clip ? "hidden" : "visible" }, parent);
  }
  /* small uppercase label with tracking */
  function label(parent, s, x, y, o) {
    o = o || {};
    return text(parent, String(s || "").toUpperCase(), { left: x + "px", top: y + "px", fontFamily: F.bold, fontSize: (o.size || 20) + "px",
      letterSpacing: "0.14em", color: o.color || T.ink2, width: o.w ? o.w + "px" : undefined, textAlign: o.align || "left" });
  }
  /* pill chip */
  function chip(parent, s, x, y, o) {
    o = o || {};
    const size = o.size || 20, padX = o.padX || 14, h = Math.round(size * 1.75);
    const w = Math.ceil(measure(String(s).toUpperCase(), size, F.bold, 0.12)) + padX * 2;
    const c = el({ left: x + "px", top: y + "px", width: w + "px", height: h + "px", borderRadius: h / 2 + "px", boxSizing: "border-box",
      background: o.bg || T.accent, color: o.color || "#111", border: o.line ? `1px solid ${o.line}` : "none" }, parent);
    text(c, String(s).toUpperCase(), { left: "0px", top: "0px", width: w + "px", height: h + "px", lineHeight: h + "px", textAlign: "center",
      fontSize: size + "px", letterSpacing: "0.12em", color: o.color || "#111" });
    c._w = w; c._h = h; return c;
  }
  function hairline(parent, x, y, w, o) {
    o = o || {};
    return el({ left: x + "px", top: y + "px", width: w + "px", height: (o.h || 1) + "px", background: o.color || T.line, transformOrigin: "0 50%" }, parent);
  }
  /* box positioned in the part's room: the design box dw x dh scaled to fit the zone,
     aligned toward the speaker-free edge (side parts) or centred */
  /* a portrait frame's part that is a full-screen card (a Short's counter, product card, code): the
     channel's dark grid ground with the ember glow fills the frame and the part stands large in
     the middle of it */
  let grounded = false;
  function tallGround() {
    if (grounded) return;
    grounded = true;
    const g = el({ left: "0px", top: "0px", width: P.w + "px", height: P.h + "px",
      background: "radial-gradient(ellipse at 50% 38%, #23252B 0, #15161A 55%, #0B0C0E 100%)" });
    el({ left: "0px", top: "0px", width: P.w + "px", height: P.h + "px", opacity: 0.07,
      backgroundImage: "linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)", backgroundSize: "64px 64px" }, g);
    el({ left: "0px", top: "0px", width: P.w + "px", height: P.h + "px", opacity: 0.3,
      background: "radial-gradient(ellipse 80% 30% at 50% 104%, #FF6A1A 0, rgba(255,106,26,.35) 45%, rgba(0,0,0,0) 100%)" }, g);
    K.stage.insertBefore(g, K.stage.firstChild);
  }
  function room(dw, dh, align, valign) {
    const tallFull = P.h > P.w && P.full;
    if (tallFull) tallGround();
    /* a portrait part that is not a full-screen card is a banner over the picture's top (4-20 %), above the
       speaker's head: the face (20-46 %) and the caption band (60-74 %) stay free */
    const banner = P.h > P.w && !tallFull;
    const z = tallFull ? { left: P.w * 0.03, top: P.h * 0.08, width: P.w * 0.94, height: P.h * 0.82 }
      : banner ? { left: P.w * 0.04, top: P.h * 0.04, width: P.w * 0.92, height: P.h * 0.16 } : P.zone;
    if (tallFull) valign = "center"; else if (banner) valign = "top";
    const s = Math.min(z.width / dw, z.height / dh, tallFull ? 4.2 : P.h > P.w ? 2.4 : 1.6);
    const w = dw * s, h = dh * s;
    /* a portrait frame has no free side beside the speaker: parts sit in the middle of it */
    const a = P.h > P.w ? "center" : align || (P.side === "left" ? "left" : P.side === "right" ? "right" : "center");
    const x = a === "right" ? z.left + z.width - w : a === "center" ? z.left + (z.width - w) / 2 : z.left;
    const va = valign || "center";
    const y = va === "top" ? z.top : va === "bottom" ? z.top + z.height - h : z.top + (z.height - h) / 2;
    const g = el({ left: x + "px", top: y + "px", width: dw + "px", height: dh + "px", transformOrigin: "0 0", transform: `scale(${s})` });
    return { g, s, x, y, w, h, dw, dh };
  }
  /* the whole canvas for a full-screen scene, scaled from a 1920x1080 design */
  function full() {
    const s = Math.min(P.w / 1920, P.h / 1080), x = (P.w - 1920 * s) / 2, y = (P.h - 1080 * s) / 2;
    const g = el({ left: x + "px", top: y + "px", width: "1920px", height: "1080px", transformOrigin: "0 0", transform: `scale(${s})` });
    return { g, s };
  }
  /* full-screen ground: deep neutral gradient, faint 64 px grid, soft vignette. opaque by default
     (a designed scene replaces the picture); light=true gives the light UI ground. */
  function ground(tl, parent, o) {
    o = o || {}; const t = time(o.exit);
    const g = el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0,
      background: o.light ? `radial-gradient(ellipse at 50% 40%, #FFFFFF 0, ${L.bg} 70%, #E9EBEF 100%)`
        : "radial-gradient(ellipse at 50% 38%, #23252B 0, #15161A 55%, #0B0C0E 100%)" }, parent);
    if (!o.light) el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0.07,
      backgroundImage: "linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)", backgroundSize: "64px 64px" }, g);
    /* the channel's ember glow rising from the floor (same family as the product hero plate) */
    if (!o.light && o.embers !== false) el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0.22,
      background: "radial-gradient(ellipse 70% 38% at 50% 108%, #FF6A1A 0, rgba(255,106,26,.35) 45%, rgba(0,0,0,0) 100%)" }, g);
    tl.fromTo(g, { opacity: 0 }, { opacity: o.opacity == null ? 1 : o.opacity, duration: 0.28, ease: "power2.out", immediateRender: false }, Math.max(0, t.inAt - 0.05));
    tl.to(g, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt);
    return g;
  }

  /* ---------- motion ---------- */
  /* standard entrances: rise (y + fade), slide (x), scale (from 0.96), mask (clip reveal) */
  function enter(tl, target, at, how, o) {
    o = o || {}; const d = o.d || 0.55, e = o.ease || "expo.out";
    if (how === "slide") { tl.fromTo(target, { opacity: 0, x: o.dx || (P.side === "right" ? 40 : -40) }, { opacity: 1, x: 0, duration: d, ease: e, immediateRender: false }, at); }
    else if (how === "scale") { tl.fromTo(target, { opacity: 0, scale: o.from || 0.96 }, { opacity: 1, scale: 1, duration: d, ease: e, immediateRender: false }, at); }
    else if (how === "mask") { tl.fromTo(target, { clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0% 0 0)", duration: d, ease: e, immediateRender: false }, at); }
    else if (how === "maskUp") { tl.fromTo(target, { clipPath: "inset(100% 0 0 0)", y: 12 }, { clipPath: "inset(0% 0 0 0)", y: 0, duration: d, ease: e, immediateRender: false }, at); }
    else { tl.fromTo(target, { opacity: 0, y: o.dy == null ? 18 : o.dy }, { opacity: 1, y: 0, duration: d, ease: e, immediateRender: false }, at); }
    tl.set(target, { opacity: 0 }, 0);
    if (how === "mask" || how === "maskUp") tl.set(target, { opacity: 1 }, at);
  }
  function leave(tl, target, o) {
    o = o || {}; const t = time();
    tl.to(target, { opacity: 0, y: o.dy == null ? -10 : o.dy, x: o.dx || 0, duration: t.ex, ease: "power2.in" }, (o.at == null ? t.exitAt : o.at));
  }
  /* staggered rows: each enters at its beat */
  function stagger(tl, items, starts, how, o) { items.forEach((it, i) => enter(tl, it, starts[Math.min(i, starts.length - 1)], how, o)); }
  /* a stamp / settle: the only allowed visible overshoot (<= 8 %) */
  function punch(tl, target, at) {
    tl.fromTo(target, { opacity: 0, scale: 1.18 }, { opacity: 1, scale: 1, duration: 0.32, ease: "back.out(1.6)", immediateRender: false }, at);
    tl.set(target, { opacity: 0 }, 0);
  }
  /* gentle life during a hold: 1-2 px drift, never a wobble */
  function drift(tl, target, t0, t1) {
    if (t1 - t0 < 0.8) return;
    tl.to(target, { y: "-=3", duration: (t1 - t0), ease: "sine.inOut" }, t0);
  }

  /* ---------- numbers (German format) ---------- */
  function parse(v) {                               // number or "1.183 g" / "79,99 €" -> {num, dec, pre, suf, grouped}
    if (typeof v === "number") return { num: v, dec: Number.isInteger(v) ? 0 : (String(v).split(".")[1] || "").length, pre: "", suf: "", grouped: Math.abs(v) >= 1000 };
    return K.parseNumber(String(v));
  }
  function fmt(v, dec, grouped) {
    const f = Math.abs(v).toFixed(dec || 0).split(".");
    const whole = (grouped === false) ? f[0] : f[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return (v < 0 ? "−" : "") + (dec ? whole + "," + f[1] : whole);
  }
  function money(v) { return fmt(v, 2, true) + " €"; }
  /* roll el's text from a to b over [at, at+d] (tabular figures keep the width still) */
  function roll(tl, el2, a, b, at, d, o) {
    o = o || {}; const st = { v: a }; const dec = o.dec == null ? 0 : o.dec;
    const show = (v) => (o.pre || "") + fmt(v, dec, o.grouped) + (o.suf || "");
    el2.textContent = show(a);
    tl.fromTo(st, { v: a }, { v: b, duration: d, ease: o.ease || "expo.out", immediateRender: false, onUpdate: () => { el2.textContent = show(st.v); } }, at);
  }

  /* ---------- icons (stroke 2, 24 grid; drawn, never emoji) ---------- */
  const ICON = {
    cart: "M3 4h2l2.4 10.2a2 2 0 0 0 2 1.6h7.7a2 2 0 0 0 2-1.5L21 8H6.2M10 20.5a1 1 0 1 0 0-.1M17 20.5a1 1 0 1 0 0-.1",
    search: "M10.5 18a7.5 7.5 0 1 1 0-15 7.5 7.5 0 0 1 0 15zM16 16l5 5",
    clock: "M12 21a8.5 8.5 0 1 1 0-17 8.5 8.5 0 0 1 0 17zM12 8v4.5l3 2M5 3.5 2.5 6M19 3.5 21.5 6",
    check: "M4.5 12.5l5 5 10-11",
    truck: "M2 6h11v10H2zM13 9h4.5l3.5 3.5V16h-8M6 19a1.8 1.8 0 1 0 0-.1M17 19a1.8 1.8 0 1 0 0-.1",
    lock: "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3",
    arrow: "M4 12h15M14 7l5 5-5 5",
    info: "M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18zM12 11v6M12 7.5v.1",
    calendar: "M4 6h16v14H4zM4 10h16M8 3.5v4M16 3.5v4",
    home: "M3.5 11 12 4l8.5 7M6 9.5V20h12V9.5",
    bolt: "M13 2.5 5 13.5h6l-1 8 8-11h-6z",
    globe: "M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18zM3 12h18M12 3c3 3.2 3 14.8 0 18M12 3c-3 3.2-3 14.8 0 18",
    plus: "M12 5v14M5 12h14",
  };
  function icon(parent, name, x, y, size, color, sw) {
    const sv = K.svgBox(size, size, parent, { left: x + "px", top: y + "px" });
    K.svg("path", { d: ICON[name] || ICON.info, fill: "none", stroke: color || T.ink, "stroke-width": sw || 2, "stroke-linecap": "round", "stroke-linejoin": "round",
      transform: `scale(${size / 24})`, "vector-effect": "non-scaling-stroke" }, sv.svg);
    return sv.box;
  }

  /* ---------- UI kit: caret typing, cursor + click ripple ---------- */
  /* type s into el between [t0, t1] (characters appear evenly; caret blinks before/after) */
  function typeText(tl, el2, s, t0, t1, o) {
    o = o || {}; const chars = Array.from(String(s)), n = chars.length, st = { k: 0 };
    el2.textContent = "";
    tl.fromTo(st, { k: 0 }, { k: n, duration: Math.max(0.05, t1 - t0), ease: "none", immediateRender: false,
      onUpdate: () => { el2.textContent = chars.slice(0, Math.round(st.k)).join(""); } }, t0);
  }
  function caret(tl, parent, x, y, h, color, t0, t1) {
    const c = el({ left: x + "px", top: y + "px", width: "3px", height: h + "px", background: color || L.focus, borderRadius: "2px" }, parent);
    for (let t = t0; t < t1; t += 0.53) tl.set(c, { opacity: Math.round((t - t0) / 0.53) % 2 ? 0 : 1 }, t);
    tl.set(c, { opacity: 0 }, t1);
    return c;
  }
  /* an arrow cursor that moves along points [[x,y,t],...] and ripples on clicks (t list) */
  function cursor(tl, parent, path, clicks, o) {
    o = o || {}; const size = o.size || 34;
    const box = el({ left: "0px", top: "0px", width: size + "px", height: size + "px", opacity: 0 }, parent);
    const sv = K.svg("svg", { width: size, height: size, viewBox: "0 0 24 24" }, box);
    K.svg("path", { d: "M5 3l13.5 10.2-6 .9 3.4 6.6-2.4 1.2-3.4-6.7L5 19.6z", fill: "#111", stroke: "#fff", "stroke-width": 1.4, "stroke-linejoin": "round" }, sv);
    box.style.filter = "drop-shadow(0 3px 5px rgba(0,0,0,.35))";
    if (!path.length) return box;
    tl.set(box, { x: path[0][0], y: path[0][1] }, 0);
    tl.to(box, { opacity: 1, duration: 0.2 }, path[0][2]);
    for (let i = 1; i < path.length; i++) {
      tl.to(box, { x: path[i][0], y: path[i][1], duration: Math.max(0.12, path[i][2] - path[i - 1][2]), ease: "power3.inOut" }, path[i - 1][2]);
    }
    (clicks || []).forEach((c) => {
      const r = el({ left: (c[0] - 22) + "px", top: (c[1] - 22) + "px", width: "44px", height: "44px", borderRadius: "50%", border: `2px solid ${o.ripple || L.focus}`, opacity: 0 }, parent);
      tl.fromTo(r, { opacity: 0.9, scale: 0.3 }, { opacity: 0, scale: 1.4, duration: 0.45, ease: "expo.out", immediateRender: false }, c[2]);
      tl.to(box, { scale: 0.86, duration: 0.07, ease: "power2.out" }, c[2] - 0.07);
      tl.to(box, { scale: 1, duration: 0.14, ease: "power2.out" }, c[2]);
    });
    return box;
  }

  /* ---------- pictures ---------- */
  /* a supplied cut-out (P.images[i]) as a clean sticker: even white edge (drop-shadow ring), soft shadow */
  function picture(parent, i, x, y, w, h, o) {
    o = o || {}; const src = (P.images || [])[i];
    const box = el({ left: x + "px", top: y + "px", width: w + "px", height: h + "px" }, parent);
    if (!src) return box;
    const img = el({ left: "0px", top: "0px", width: w + "px", height: h + "px" }, box, "img");
    img.src = src; img.style.objectFit = "contain";
    const edge = o.edge == null ? 5 : o.edge;
    img.style.filter = o.silhouette
      ? "brightness(0) drop-shadow(0 0 1px rgba(255,255,255,.55))"
      : (edge ? `drop-shadow(0 0 0 #fff) drop-shadow(${edge}px 0 0 #fff) drop-shadow(-${edge}px 0 0 #fff) drop-shadow(0 ${edge}px 0 #fff) drop-shadow(0 -${edge}px 0 #fff) ` : "") + "drop-shadow(0 16px 22px rgba(0,0,0,.45))";
    return box;
  }

  return { T, L, F, spec, time, beats, el, text, measure, fitSize, panel, label, chip, hairline, room, full, ground,
    enter, leave, stagger, punch, drift, parse, fmt, money, roll, icon, typeText, caret, cursor, picture };
})();
