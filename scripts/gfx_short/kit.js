/* Graphics-first Short motion kit. Reads PLAN (see plan_*.py), builds the DOM and one paused GSAP
   timeline. Deterministic: no clock, no Math.random (seeded RNG). All times are seconds of the Short. */
const W = 1080, H = 1920;
const stage = document.getElementById("stage");
const tl = gsap.timeline({ paused: true });
let seed = 7;
const rnd = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
const INK = "#14141c", YEL = "#ffd400", RED = "#e63946", GRN = "#27c46b", BLU = "#0b3d91", PAPER = "#efe9de";

function div(cls, css, html, parent) {
  const d = document.createElement("div");
  d.className = cls || "";
  Object.assign(d.style, { position: "absolute" }, css || {});
  if (html !== undefined) d.innerHTML = html;
  (parent || stage).appendChild(d);
  return d;
}
const IMGS = [];
/* every picture is a CSS background (contain): the render captures those reliably, <img> elements it did not */
function img(src, css, parent) {
  const pre = new Image();
  pre.src = src;
  IMGS.push(pre);
  const d = document.createElement("div");
  Object.assign(d.style, { position: "absolute", background: "url(" + src + ") center / contain no-repeat" }, css || {});
  delete d.style.objectFit;
  (parent || stage).appendChild(d);
  return d;
}
/* a centred box: left/top = its centre */
function box(cls, x, y, w, h, css, html, parent) {
  const d = div(cls, Object.assign({ left: x + "px", top: y + "px", width: w + "px", height: h + "px" }, css || {}), html, parent);
  gsap.set(d, { xPercent: -50, yPercent: -50 });
  return d;
}
function show(el, t0, t1) {
  gsap.set(el, { autoAlpha: 0 });
  tl.set(el, { autoAlpha: 1 }, t0);
  tl.set(el, { autoAlpha: 0 }, t1);
}
function from(el, vars, to, t) {
  gsap.set(el, vars);  /* the start state holds from frame 0: nothing shows before its moment */
  tl.fromTo(el, vars, Object.assign({ immediateRender: false }, to), t);
}
function scene(t0, t1, plate) {
  const g = div("scene", { left: 0, top: 0, width: W + "px", height: H + "px", overflow: "hidden" });
  show(g, t0, t1);
  {
    /* THE background: the black grid, on every full-frame scene (the `plate` argument is ignored on purpose) */
    const grid = PLAN.assets.dark;
    const pre = new Image();
    pre.src = grid;
    IMGS.push(pre);
    g.style.background = "url(" + grid + ") center / cover no-repeat";
  }
  return g;
}
function shake(t, amp, dur) {
  const n = Math.round(dur * 30);
  for (let i = 0; i < n; i++) {
    const k = 1 - i / n;
    tl.set(stage, { x: (rnd() - 0.5) * 2 * amp * k, y: (rnd() - 0.5) * 2 * amp * k }, t + i / 30);
  }
  tl.set(stage, { x: 0, y: 0 }, t + dur);
}
function wipe(t, color) {
  const b = div("wipe", { left: "-30%", top: "-10%", width: "160%", height: "120%", background: color || YEL, transform: "skewX(-14deg)" });
  gsap.set(b, { xPercent: -110, autoAlpha: 0 });
  tl.set(b, { autoAlpha: 1 }, t);
  tl.to(b, { xPercent: 0, duration: 0.2, ease: "power3.in" }, t);
  tl.to(b, { xPercent: 110, duration: 0.24, ease: "power3.out" }, t + 0.2);
  tl.set(b, { autoAlpha: 0 }, t + 0.5);
  b.style.zIndex = 30;
}
function emojiSticker(g, e) {
  /* smooth fly in / hold with a slow float / fly out */
  const s = e.size || 220, dur = e.dur || 1.6, t = e.t;
  const d = box("emoji", e.x, e.y, s, s, {}, "", g);
  img(e.src, { left: 0, top: 0, width: "100%", height: "100%", filter: "drop-shadow(0 14px 18px rgba(0,0,0,.35))" }, d);
  gsap.set(d, { autoAlpha: 0 });
  const rot = (e.rot !== undefined ? e.rot : (rnd() < 0.5 ? -10 : 10));
  from(d, { autoAlpha: 0, scale: 0.2, y: 150, rotation: rot * -2.4 },
       { autoAlpha: 1, scale: 1, y: 0, rotation: rot, duration: 0.55, ease: "back.out(1.5)" }, t);
  tl.to(d, { y: -16, rotation: rot * 0.5, duration: Math.max(0.4, dur - 1.0), ease: "sine.inOut" }, t + 0.55);
  tl.to(d, { autoAlpha: 0, scale: 0.35, y: -190, rotation: rot * 2.2, duration: 0.45, ease: "power2.in" }, t + dur - 0.45);
  tl.set(d, { autoAlpha: 0 }, t + dur);
}
function logoSticker(g, src, x, y, w, t, t1, rot) {
  const d = box("logo", x, y, w, w, { filter: "drop-shadow(0 12px 16px rgba(0,0,0,.35))" }, "", g);
  img(src, { left: 0, top: 0, width: "100%", height: "100%", objectFit: "contain", borderRadius: "18px" }, d);
  gsap.set(d, { autoAlpha: 0 });
  from(d, { autoAlpha: 0, scale: 2.6, rotation: rot * 3 }, { autoAlpha: 1, scale: 1, rotation: rot, duration: 0.42, ease: "back.out(1.7)" }, t);
  tl.to(d, { scale: 1.06, duration: 0.5, ease: "sine.inOut", yoyo: true, repeat: 3 }, t + 0.5);
  tl.to(d, { autoAlpha: 0, scale: 0.4, rotation: rot - 25, duration: 0.35, ease: "power2.in" }, t1 - 0.38);
}
function burst(cx, cy, r, points, fill, stroke) {
  let p = "";
  for (let i = 0; i < points * 2; i++) {
    const a = (Math.PI * i) / points, rr = i % 2 ? r * 0.8 : r;
    p += (i ? "L" : "M") + (cx + Math.cos(a) * rr).toFixed(1) + " " + (cy + Math.sin(a) * rr).toFixed(1);
  }
  return `<svg width="${r * 2}" height="${r * 2}" viewBox="0 0 ${r * 2} ${r * 2}" style="position:absolute;left:0;top:0;overflow:visible"><path d="${p}Z" fill="${fill}" stroke="${stroke}" stroke-width="8" stroke-linejoin="round"/></svg>`;
}
const TXT = (size, color, extra) => Object.assign({
  fontFamily: "'Poppins ExtraBold','Anton',sans-serif", fontSize: size + "px", color, lineHeight: 1.0,
  whiteSpace: "nowrap", textAlign: "center", letterSpacing: "-1px",
}, extra || {});

/* ---------------------------------------------------------------- scenes */
const SCENES = {
  calendar(b) {
    const g = scene(b.t0, b.t1, PLAN.assets.paper);
    const card = box("cal", 540, 760, 760, 800, { background: "#fff", borderRadius: "56px", boxShadow: "0 40px 70px rgba(0,0,0,.35)", overflow: "hidden" }, "", g);
    const band = div("", { left: 0, top: 0, width: "100%", height: "230px", background: b.bandColor || RED }, "", card);
    [150, 610].forEach(x => div("", { left: x + "px", top: "-26px", width: "40px", height: "110px", background: "#333", borderRadius: "20px" }, "", card));
    const m1 = div("", TXT(110, "#fff", { left: 0, top: "62px", width: "100%" }), b.from, band);
    const m2 = div("", TXT(110, "#fff", { left: 0, top: "62px", width: "100%" }), b.to, band);
    const day = div("", TXT(470, INK, { left: 0, top: "230px", width: "100%", fontFamily: "'Anton',sans-serif", letterSpacing: "0" }), b.day, card);
    const sub = box("", 540, 1250, 900, 120, TXT(84, INK, { background: YEL, borderRadius: "28px", paddingTop: "12px", boxSizing: "border-box" }), b.sub, g);
    gsap.set(m2, { autoAlpha: 0 });
    from(card, { y: 1500, rotation: -16, scale: 0.55 }, { y: 0, rotation: -3, scale: 1, duration: 0.7, ease: "back.out(1.3)" }, b.t0 + 0.02);
    tl.to(m1, { rotationX: -90, autoAlpha: 0, duration: 0.18, ease: "power2.in", transformOrigin: "50% 100%" }, b.t0 + 0.62);
    from(m2, { rotationX: 90, autoAlpha: 0 }, { rotationX: 0, autoAlpha: 1, duration: 0.24, ease: "back.out(2)", transformOrigin: "50% 0%" }, b.t0 + 0.8);
    from(day, { y: -620, scale: 1.7, autoAlpha: 0 }, { y: 0, scale: 1, autoAlpha: 1, duration: 0.7, ease: "bounce.out" }, b.t0 + 0.78);
    shake(b.t0 + 1.2, 14, 0.22);
    from(sub, { scale: 0, rotation: 8 }, { scale: 1, rotation: -2, duration: 0.5, ease: "elastic.out(1,0.55)" }, b.t0 + 1.25);
    tl.to(card, { rotation: 2.5, duration: 0.9, ease: "sine.inOut", yoyo: true, repeat: 1 }, b.t0 + 1.0);
    tl.to([card, sub], { y: "-=420", rotation: 14, autoAlpha: 0, scale: 0.8, duration: 0.45, ease: "power2.in" }, b.t1 - 0.46);
    (b.logos || []).forEach(l => logoSticker(g, l.src, l.x, l.y, l.w, b.t0 + l.dt, b.t1, l.rot));
    return g;
  },

  brochure(b) {
    const g = scene(b.t0, b.t1, PLAN.assets.dark);
    g.style.perspective = "1600px";
    const pw = 800, ph = 1411, sc = 1.12;
    const page = box("page", 540, 1000, pw * sc, ph * sc, { transformOrigin: "50% 50%", boxShadow: "0 50px 90px rgba(0,0,0,.6)", borderRadius: "14px", overflow: "hidden", background: "#fff" }, "", g);
    /* the page is a CSS background (like the plate): the render captures those reliably, a big <img> it did not */
    { const pre = new Image(); pre.src = b.page; IMGS.push(pre); }
    page.style.background = "#fff url(" + b.page + ") center / 100% 100% no-repeat";
    /* marker rectangle round the firework block */
    const R = b.hl;
    const svg = div("", { left: 0, top: 0, width: "100%", height: "100%" }, `<svg width="100%" height="100%" viewBox="0 0 ${pw} ${ph}" style="position:absolute;left:0;top:0"><rect id="hlr" x="${R[0]}" y="${R[1]}" width="${R[2]}" height="${R[3]}" rx="26" fill="none" stroke="${RED}" stroke-width="12" stroke-dasharray="${2 * (R[2] + R[3])}" stroke-dashoffset="${2 * (R[2] + R[3])}"/></svg>`, page);
    const rect = svg.querySelector("#hlr");
    from(page, { y: 1300, rotationX: 42, rotationZ: -7 }, { y: 0, rotationX: 6, rotationZ: -1.5, duration: 0.8, ease: "expo.out" }, b.t0);
    const dur = b.t1 - b.t0;
    const ox = (R[0] + R[2] / 2) / pw * 100, oy = (R[1] + R[3] / 2) / ph * 100;
    tl.set(page, { transformOrigin: ox + "% " + oy + "%" }, b.t0 + 0.9);
    tl.to(page, { scale: b.zoom || 1.7, y: (b.dy || 140), duration: dur - 0.9, ease: "power2.inOut" }, b.t0 + 0.95);
    tl.to(rect, { strokeDashoffset: 0, duration: 0.55, ease: "power2.out" }, b.t0 + 1.0);
    tl.to(page, { rotationZ: 1.5, duration: dur - 0.9, ease: "sine.inOut" }, b.t0 + 0.9);
    const chip = box("chip", 540, 215, 880, 130, TXT(78, INK, { background: YEL, borderRadius: "30px", paddingTop: "22px", boxSizing: "border-box", boxShadow: "0 14px 0 rgba(0,0,0,.35)" }), b.chip, g);
    from(chip, { x: -1300, rotation: -6 }, { x: 0, rotation: -2, duration: 0.55, ease: "back.out(1.5)" }, b.t0 + 0.25);
    const lab = box("lab", 540, 1710, 940, 120, TXT(84, "#fff", { background: RED, borderRadius: "28px", paddingTop: "18px", boxSizing: "border-box", boxShadow: "0 12px 0 rgba(0,0,0,.4)" }), b.label, g);
    from(lab, { x: 1300, rotation: 5 }, { x: 0, rotation: 1.5, duration: 0.5, ease: "back.out(1.4)" }, b.t0 + 1.1);
    tl.to([chip, lab], { autoAlpha: 0, y: "+=60", duration: 0.3, ease: "power2.in" }, b.t1 - 0.34);
    tl.to(page, { y: "+=900", rotationX: -20, autoAlpha: 0, duration: 0.4, ease: "power2.in" }, b.t1 - 0.42);
    (b.logos || []).forEach(l => logoSticker(g, l.src, l.x, l.y, l.w, b.t0 + l.dt, b.t1, l.rot));
    return g;
  },

  article(b) {
    const g = scene(b.t0, b.t1, b.plate || PLAN.assets.paper);
    const d = b.t1 - b.t0;
    /* rank badge: slams in */
    const rankW = Math.max(560, Math.round(b.rank.length * (b.rankSize || 170) * 0.64 + 90));
    const rank = box("rank", 40 + rankW / 2, 250, rankW, 230, TXT(b.rankSize || 170, INK, { background: "#fff", borderRadius: "44px", paddingTop: "20px", boxSizing: "border-box", boxShadow: "0 18px 0 " + (b.accent || RED) }), b.rank, g);
    from(rank, { scale: 3.4, rotation: -14, autoAlpha: 0 }, { scale: 1, rotation: -4, autoAlpha: 1, duration: 0.34, ease: "power4.out" }, b.t0 + 0.04);
    shake(b.t0 + 0.3, 12, 0.18);
    if (b.tag) {
      const wide = rankW > 600;
      const tag = box("tag", wide ? 40 + 220 : 1040 - 220, wide ? 440 : 250, 440, 120, TXT(62, INK, { background: YEL, borderRadius: "26px", paddingTop: "22px", boxSizing: "border-box" }), b.tag, g);
      from(tag, { x: 700, rotation: 12 }, { x: 0, rotation: 5, duration: 0.5, ease: "back.out(1.6)" }, b.t0 + 0.35);
      tl.to(tag, { autoAlpha: 0, y: -80, duration: 0.3, ease: "power2.in" }, b.t1 - 0.36);
    }
    /* product */
    const pw = b.pw || 880, ph = b.ph || 880;
    const holder = box("prod", 540, 880, pw, ph, {}, "", g);
    const glow = div("", { left: "50%", top: "50%", width: "120%", height: "120%", background: "radial-gradient(circle, " + (b.glow || "rgba(255,212,0,.55)") + " 0%, rgba(255,212,0,0) 62%)", transform: "translate(-50%,-50%)" }, "", holder);
    const pic = img(b.img, { left: 0, top: 0, width: "100%", height: "100%", objectFit: "contain", filter: "drop-shadow(0 34px 30px rgba(0,0,0,.45)) drop-shadow(0 0 0 #fff)" }, holder);
    const shine = div("", { left: "-30%", top: 0, width: "26%", height: "100%", background: "linear-gradient(100deg, rgba(255,255,255,0), rgba(255,255,255,.85), rgba(255,255,255,0))", transform: "skewX(-18deg)", mixBlendMode: "soft-light" }, "", holder);
    from(holder, { x: 1200, y: 920, rotation: 38, scale: 0.45, autoAlpha: 0 }, { x: 0, y: 0, rotation: -3, scale: 1, autoAlpha: 1, duration: 0.8, ease: "back.out(1.25)" }, b.t0 + 0.34);
    tl.fromTo(glow, { scale: 0.4, autoAlpha: 0 }, { scale: 1.05, autoAlpha: 1, duration: 0.7, ease: "power2.out", immediateRender: false }, b.t0 + 0.5);
    from(shine, { left: "-35%" }, { left: "125%", duration: 0.7, ease: "power1.inOut" }, b.t0 + 1.15);
    from(shine, { left: "-35%" }, { left: "125%", duration: 0.7, ease: "power1.inOut" }, b.t0 + Math.max(2.2, d * 0.6));
    /* float: bob + sway + slow push for the whole sentence */
    tl.to(holder, { y: -22, rotation: 2.4, duration: 1.1, ease: "sine.inOut", yoyo: true, repeat: Math.max(1, Math.floor((d - 1.3) / 1.1)) }, b.t0 + 1.15);
    tl.to(pic, { scale: 1.1, duration: d - 0.6, ease: "none", transformOrigin: "50% 60%" }, b.t0 + 0.4);
    /* name: letters */
    const nameAt = b.nameAt !== undefined ? b.nameAt : b.t0 + 1.0;
    const name = box("name", 540, 1390, 1000, 150, TXT(b.nameSize || 120, "#fff", { textShadow: "0 8px 0 rgba(0,0,0,.55)" }), "", g);
    const hl = div("", { left: "4%", top: "78%", width: "92%", height: "16%", background: b.hlColor || YEL, borderRadius: "10px", transformOrigin: "0 50%" }, "", name);
    const letters = [...b.name].map(ch => { const s = document.createElement("span"); s.textContent = ch === " " ? " " : ch; s.style.display = "inline-block"; s.style.position = "relative"; name.appendChild(s); return s; });
    from(hl, { scaleX: 0 }, { scaleX: 1, duration: 0.45, ease: "power3.out" }, nameAt);
    gsap.set(letters, { autoAlpha: 0 });
    tl.fromTo(letters, { y: 80, autoAlpha: 0, rotation: () => (rnd() - 0.5) * 30 }, { y: 0, autoAlpha: 1, rotation: 0, duration: 0.34, ease: "back.out(2)", stagger: 0.035, immediateRender: false }, nameAt);
    tl.to(name, { autoAlpha: 0, y: "+=70", duration: 0.32, ease: "power2.in" }, b.t1 - 0.36);
    /* price lives inside the graphic: starburst with count-up */
    if (b.price) {
      const px = b.priceX || 830, py = b.priceY || 1000;
      const sb = box("price", px, py, 400, 400, {}, burst(200, 200, 190, 14, YEL, INK), g);
      const num = div("", TXT(118, INK, { left: 0, top: "126px", width: "100%", fontFamily: "'Anton',sans-serif", letterSpacing: "0" }), "0,00", sb);
      const eur = div("", TXT(54, RED, { left: 0, top: "262px", width: "100%" }), b.priceNote || "EURO", sb);
      const t = b.priceAt !== undefined ? b.priceAt : b.t0 + d * 0.55;
      from(sb, { scale: 0, rotation: -80, autoAlpha: 0 }, { scale: 1, rotation: -10, autoAlpha: 1, duration: 0.7, ease: "elastic.out(1,0.5)" }, t);
      const cnt = { v: 0 }, target = b.price;
      tl.to(cnt, { v: target, duration: 0.6, ease: "power2.out", onUpdate: () => { num.textContent = cnt.v.toFixed(2).replace(".", ","); } }, t + 0.1);
      tl.to(sb, { scale: 1.08, rotation: -6, duration: 0.5, ease: "sine.inOut", yoyo: true, repeat: Math.max(1, Math.floor((b.t1 - t - 0.9) / 0.5)) }, t + 0.75);
      shake(t + 0.12, 10, 0.16);
      tl.to(sb, { scale: 0, rotation: 60, autoAlpha: 0, duration: 0.4, ease: "back.in(1.6)" }, b.t1 - 0.42);
    }
    /* exit: product flies away (long, with spin) */
    tl.to(holder, { x: 900, y: -500, rotation: 40, scale: 1.35, autoAlpha: 0, duration: 0.5, ease: "power2.in" }, b.t1 - 0.5);
    tl.to(rank, { x: -700, rotation: -12, autoAlpha: 0, duration: 0.4, ease: "power2.in" }, b.t1 - 0.42);
    (b.logos || []).forEach(l => logoSticker(g, l.src, l.x, l.y, l.w, b.t0 + l.dt, b.t1, l.rot));
    return g;
  },

  hero(b) {
    /* product slams in huge over German flag bars, three keyword lines land on the spoken words */
    const g = scene(b.t0, b.t1, b.plate || PLAN.assets.dark);
    ["#000", "#dd0000", "#ffce00"].forEach((c, i) => {
      const bar = div("", { left: "-20%", top: (360 + i * 150) + "px", width: "140%", height: "150px", background: c, transform: "rotate(-9deg)", opacity: 0.95 }, "", g);
      from(bar, { x: i % 2 ? 1500 : -1500 }, { x: 0, duration: 0.5, ease: "power4.out" }, b.t0 + 0.05 + i * 0.07);
      tl.to(bar, { x: i % 2 ? -1500 : 1500, duration: 0.45, ease: "power3.in" }, b.t1 - 0.5);
    });
    const h = box("prod", 540, 1040, 1000, 1000, {}, "", g);
    const pic = img(b.img, { left: 0, top: 0, width: "100%", height: "100%", objectFit: "contain", filter: "drop-shadow(0 40px 36px rgba(0,0,0,.65))" }, h);
    from(h, { scale: 3.2, rotation: -28, autoAlpha: 0, y: 500 }, { scale: 1, rotation: -5, autoAlpha: 1, y: 0, duration: 0.55, ease: "power4.out" }, b.t0 + 0.1);
    shake(b.t0 + 0.55, 20, 0.28);
    tl.to(h, { y: -26, rotation: 3, duration: 1.0, ease: "sine.inOut", yoyo: true, repeat: Math.max(1, Math.floor((b.t1 - b.t0) / 1.0)) }, b.t0 + 0.9);
    tl.to(h, { y: -900, rotation: 25, scale: 1.4, autoAlpha: 0, duration: 0.5, ease: "power2.in" }, b.t1 - 0.5);
    (b.lines || []).forEach((l, i) => {
      const t = l.t !== undefined ? l.t : b.t0 + 0.5 + i * 0.5;
      const w = box("kw", 540, 250 + i * 150, 1040, 150, TXT(l.size || 130, l.color || "#fff", { fontFamily: "'Anton',sans-serif", letterSpacing: "3px", webkitTextStroke: "12px " + INK, paintOrder: "stroke fill", textShadow: "0 12px 0 rgba(0,0,0,.5)" }), l.text, g);
      from(w, { scale: 4, rotation: -10 + i * 8, autoAlpha: 0 }, { scale: 1, rotation: -3 + i * 3, autoAlpha: 1, duration: 0.3, ease: "power4.out" }, t);
      shake(t + 0.2, 10, 0.18);
      tl.to(w, { autoAlpha: 0, x: i % 2 ? 900 : -900, duration: 0.35, ease: "power2.in" }, b.t1 - 0.4);
    });
    (b.logos || []).forEach(l => logoSticker(g, l.src, l.x, l.y, l.w, b.t0 + l.dt, b.t1, l.rot));
    return g;
  },

  doc(b) {
    /* a permit form that gets crossed out, then the banner */
    const g = scene(b.t0, b.t1, b.plate || PLAN.assets.paper);
    const card = box("doc", 540, 780, 760, 1000, { background: "#fff", borderRadius: "22px", boxShadow: "0 40px 70px rgba(0,0,0,.4)" }, "", g);
    div("", TXT(54, INK, { left: 0, top: "46px", width: "100%", whiteSpace: "normal", lineHeight: 1.1, padding: "0 40px", boxSizing: "border-box" }), b.title, card);
    for (let i = 0; i < 9; i++) div("", { left: "60px", top: (300 + i * 62) + "px", width: (i % 3 === 2 ? 380 : 640) + "px", height: "16px", background: "#d6d6dc", borderRadius: "8px" }, "", card);
    div("", { right: "70px", bottom: "70px", width: "150px", height: "150px", borderRadius: "50%", border: "10px solid #c9c9d2" }, "", card);
    const x = div("", { left: 0, top: 0, width: "100%", height: "100%" }, `<svg width="760" height="1000" viewBox="0 0 760 1000" style="position:absolute;left:0;top:0"><path id="x1" d="M70 150 L690 880" stroke="${RED}" stroke-width="46" stroke-linecap="round" fill="none" stroke-dasharray="1000" stroke-dashoffset="1000"/><path id="x2" d="M690 150 L70 880" stroke="${RED}" stroke-width="46" stroke-linecap="round" fill="none" stroke-dasharray="1000" stroke-dashoffset="1000"/></svg>`, card);
    from(card, { y: 1400, rotation: 14, scale: 0.6 }, { y: 0, rotation: -3, scale: 1, duration: 0.65, ease: "back.out(1.4)" }, b.t0 + 0.02);
    const tx = b.xAt !== undefined ? b.xAt : b.t0 + 0.8;
    tl.to(x.querySelector("#x1"), { strokeDashoffset: 0, duration: 0.22, ease: "power2.out" }, tx);
    tl.to(x.querySelector("#x2"), { strokeDashoffset: 0, duration: 0.22, ease: "power2.out" }, tx + 0.2);
    shake(tx + 0.4, 14, 0.2);
    tl.to(card, { rotation: 2.5, duration: 0.8, ease: "sine.inOut", yoyo: true, repeat: 2 }, b.t0 + 0.9);
    const bn = box("banner", 540, 1500, 980, 190, TXT(96, "#fff", { background: GRN, borderRadius: "34px", paddingTop: "46px", boxSizing: "border-box", boxShadow: "0 16px 0 rgba(0,0,0,.4)" }), b.banner, g);
    const bt = b.bannerAt !== undefined ? b.bannerAt : tx + 0.5;
    from(bn, { scale: 0, rotation: 10 }, { scale: 1, rotation: -2, duration: 0.55, ease: "elastic.out(1,0.55)" }, bt);
    tl.to([card, bn], { y: "+=900", rotation: 12, autoAlpha: 0, duration: 0.45, ease: "power2.in" }, b.t1 - 0.46);
    return g;
  },

  rain(b) {
    /* US dollar rain: stylised green notes (no real note design) tumbling in 3D over three depth layers.
       A transparent layer: the scene under it stays visible. Deterministic: the picture is a pure function of time. */
    const g = div("scene", { left: 0, top: 0, width: W + "px", height: H + "px", overflow: "hidden" });
    show(g, b.t0, b.t1);
    const cv = document.createElement("canvas");
    cv.width = W; cv.height = H;
    cv.style.cssText = "position:absolute;left:0;top:0;width:100%;height:100%";
    g.appendChild(cv);
    const ctx = cv.getContext("2d");
    const dur = b.t1 - b.t0, n = b.count || 64, DEN = ["1", "5", "20", "50", "100"];
    const notes = [];
    for (let i = 0; i < n; i++) {
      const r = rnd(), z = r < 0.3 ? 0.5 : r < 0.68 ? 0.75 : 1.0;
      notes.push({ z, d: DEN[Math.floor(rnd() * DEN.length)], x: rnd() * W, v: (520 + rnd() * 360) * (0.55 + z * 0.55),
        sway: 30 + rnd() * 90, ws: 1.0 + rnd() * 1.6, ph: rnd() * 6.28, rot: (rnd() - 0.5) * 1.3, rs: (rnd() - 0.5) * 1.8,
        flip: 2.4 + rnd() * 4.2, s0: i < n * 0.5 ? 0 : Math.pow(rnd(), 1.5) * dur * 0.55, y0: i < n * 0.5 ? -80 + rnd() * H * 0.9 : -200 - rnd() * 260 });
    }
    notes.sort((a, c) => a.z - c.z);
    const rr = (x, y, w, h, r) => { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
      ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); };
    const bill = (w, h, back, d) => {
      /* cream margin, green field with guilloche lines, medallion, corner numerals */
      rr(-w / 2, -h / 2, w, h, h * 0.05); ctx.fillStyle = "#e4edd0"; ctx.fill();
      const iw = w * 0.93, ih = h * 0.82, g1 = ctx.createLinearGradient(-iw / 2, -ih / 2, iw / 2, ih / 2);
      g1.addColorStop(0, back ? "#4f9a5b" : "#9fcf93"); g1.addColorStop(0.5, back ? "#3d8449" : "#82bb78"); g1.addColorStop(1, back ? "#4f9a5b" : "#9fcf93");
      rr(-iw / 2, -ih / 2, iw, ih, h * 0.04); ctx.fillStyle = g1; ctx.fill();
      ctx.save(); ctx.clip();
      ctx.strokeStyle = "rgba(20,70,35,.28)"; ctx.lineWidth = Math.max(1, h * 0.012);
      for (let k = 0; k < 9; k++) { ctx.beginPath();
        for (let x = -iw / 2; x <= iw / 2; x += iw / 48) { const y = -ih * 0.42 + k * ih * 0.105 + Math.sin((x / iw) * 16 + k * 0.9) * ih * 0.045;
          x === -iw / 2 ? ctx.moveTo(x, y) : ctx.lineTo(x, y); } ctx.stroke(); }
      ctx.restore();
      ctx.lineWidth = Math.max(2, h * 0.03); ctx.strokeStyle = "#245c34"; rr(-iw / 2, -ih / 2, iw, ih, h * 0.04); ctx.stroke();
      ctx.lineWidth = Math.max(1, h * 0.012); rr(-iw / 2 + h * 0.07, -ih / 2 + h * 0.07, iw - h * 0.14, ih - h * 0.14, h * 0.03); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(0, 0, h * 0.32, h * 0.36, 0, 0, 6.283); ctx.fillStyle = "#eaf2d9"; ctx.fill(); ctx.lineWidth = Math.max(2, h * 0.025); ctx.stroke();
      ctx.fillStyle = "#245c34"; ctx.font = "800 " + Math.round(h * 0.42) + "px 'Poppins ExtraBold',sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText("$", 0, h * 0.03);
      ctx.font = "800 " + Math.round(h * 0.25) + "px 'Poppins ExtraBold',sans-serif";
      ctx.textAlign = "left"; ctx.fillText(d, -iw / 2 + h * 0.14, -ih / 2 + h * 0.22);
      ctx.textAlign = "right"; ctx.fillText(d, iw / 2 - h * 0.14, ih / 2 - h * 0.22);
      ctx.beginPath(); ctx.arc(-iw * 0.34, 0, h * 0.12, 0, 6.283); ctx.arc(iw * 0.34, 0, h * 0.12, 0, 6.283); ctx.fillStyle = "rgba(234,242,217,.55)"; ctx.fill();
    };
    const draw = (s) => {
      ctx.clearRect(0, 0, W, H);
      for (const m of notes) {
        const u = s - m.s0;
        if (u < 0) continue;
        const y = m.y0 + m.v * u, x = m.x + Math.sin(u * m.ws + m.ph) * m.sway;
        if (y > H + 200) continue;
        const w = 330 * m.z, h = 140 * m.z, fl = Math.cos(u * m.flip + m.ph);
        ctx.save(); ctx.translate(x, y); ctx.rotate(m.rot + Math.sin(u * 1.3 + m.ph) * 0.5 + m.rs * u * 0.3);
        ctx.scale(1, Math.max(0.1, Math.abs(fl)));
        ctx.globalAlpha = m.z < 0.6 ? 0.7 : m.z < 0.9 ? 0.92 : 1;
        if (m.z >= 1) { ctx.shadowColor = "rgba(0,0,0,.4)"; ctx.shadowBlur = 16; ctx.shadowOffsetY = 9; }
        bill(w, h, fl < 0, m.d);
        ctx.shadowColor = "transparent"; ctx.globalAlpha = 0.2 * (1 - Math.abs(fl)); ctx.fillStyle = "#000";
        rr(-w / 2, -h / 2, w, h, h * 0.05); ctx.fill();
        ctx.restore();
      }
      ctx.globalAlpha = 1;
    };
    const st = { s: 0 };
    draw(0);
    tl.fromTo(st, { s: 0 }, { s: dur, duration: dur, ease: "none", onUpdate: () => draw(st.s), immediateRender: false }, b.t0);
    tl.to(g, { autoAlpha: 0, duration: 0.3, ease: "power1.in" }, b.t1 - 0.32);
    return g;
  },

  credit(b) {
    /* a small creator credit for third-party footage (bottom left, above the platform's own buttons) */
    const g = div("scene", { left: 0, top: 0, width: W + "px", height: H + "px", overflow: "hidden" });
    show(g, b.t0, b.t1);
    const c = div("credit", { left: "36px", top: (b.y || 1600) + "px", padding: "10px 22px", borderRadius: "14px",
      background: "rgba(0,0,0,.62)", color: "#fff", fontFamily: "'Poppins ExtraBold','Anton',sans-serif",
      fontSize: "30px", letterSpacing: "0px", whiteSpace: "nowrap" }, b.text, g);
    from(c, { autoAlpha: 0, x: -40 }, { autoAlpha: 1, x: 0, duration: 0.3, ease: "power2.out" }, b.t0);
    tl.to(c, { autoAlpha: 0, duration: 0.3, ease: "power1.in" }, b.t1 - 0.3);
    return g;
  },

  stamp(b) {
    /* a big rotated stamp over whatever is below (speaker): not a full scene */
    const g = div("scene", { left: 0, top: 0, width: W + "px", height: H + "px", overflow: "hidden" });
    show(g, b.t0, b.t1);
    const s = box("stamp", b.x || 540, b.y || 560, b.w || 860, 220, TXT(b.size || 120, b.color || GRN, { border: "14px solid " + (b.color || GRN), borderRadius: "34px", paddingTop: "34px", boxSizing: "border-box", background: "rgba(255,255,255,.92)" }), b.text, g);
    from(s, { scale: 4, rotation: -30, autoAlpha: 0 }, { scale: 1, rotation: b.rot || -8, autoAlpha: 1, duration: 0.3, ease: "power4.out" }, b.t0);
    shake(b.t0 + 0.24, 14, 0.2);
    tl.to(s, { rotation: (b.rot || -8) + 2, scale: 1.04, duration: 0.5, ease: "sine.inOut", yoyo: true, repeat: 1 }, b.t0 + 0.5);
    tl.to(s, { autoAlpha: 0, scale: 1.4, y: "-=80", duration: 0.35, ease: "power2.in" }, b.t1 - 0.38);
    return g;
  },

  ribbon(b) {
    /* top-left ribbon + a row of mini packshots peeking in at the bottom (speaker scenes) */
    const g = div("scene", { left: 0, top: 0, width: W + "px", height: H + "px", overflow: "hidden" });
    show(g, b.t0, b.t1);
    const r = box("ribbon", 300, 200, 560, 150, TXT(98, "#fff", { background: RED, borderRadius: "30px", paddingTop: "26px", boxSizing: "border-box", boxShadow: "0 12px 0 rgba(0,0,0,.4)" }), b.text, g);
    from(r, { x: -800, rotation: -12 }, { x: 0, rotation: -4, duration: 0.5, ease: "back.out(1.5)" }, b.t0);
    tl.to(r, { autoAlpha: 0, x: -500, duration: 0.35, ease: "power2.in" }, b.t1 - 0.38);
    (b.minis || []).forEach((m, i) => {
      const x = 200 + i * 340, y = 1180;
      const d = box("mini", x, y, 300, 300, { background: "rgba(255,255,255,.94)", borderRadius: "36px", boxShadow: "0 22px 40px rgba(0,0,0,.4)" }, "", g);
      img(m.src, { left: "6%", top: "6%", width: "88%", height: "88%", objectFit: "contain" }, d);
      const n = box("", 60, 52, 84, 84, TXT(56, "#fff", { background: INK, borderRadius: "50%", paddingTop: "10px", boxSizing: "border-box" }), m.n, d);
      from(d, { y: 700, rotation: 20 * (i - 1), scale: 0.4 }, { y: 0, rotation: 4 * (i - 1), scale: 1, duration: 0.6, ease: "back.out(1.5)" }, b.t0 + m.dt);
      tl.to(d, { y: -14, duration: 0.8, ease: "sine.inOut", yoyo: true, repeat: 3 }, b.t0 + m.dt + 0.7);
      tl.to(d, { y: 700, rotation: 20 * (i - 1), autoAlpha: 0, duration: 0.4, ease: "power2.in" }, b.t1 - 0.42 + i * 0.04);
    });
    return g;
  },

  cta(b) {
    const g = scene(b.t0, b.t1, b.plate || PLAN.assets.dark);
    const q = box("q", 540, 330, 980, 440, TXT(150, "#fff", { lineHeight: 1.05, whiteSpace: "normal", textShadow: "0 10px 0 rgba(0,0,0,.5)" }), "", g);
    const lines = b.lines.map((t, i) => { const s = div("", { position: "relative", display: "block" }, t, q); if (i === b.hot) s.style.color = YEL; return s; });
    gsap.set(lines, { autoAlpha: 0 });
    tl.fromTo(lines, { y: 200, autoAlpha: 0, scale: 1.5 }, { y: 0, autoAlpha: 1, scale: 1, duration: 0.45, ease: "back.out(1.7)", stagger: 0.2, immediateRender: false }, b.t0 + 0.1);
    (b.items || []).forEach((it, i) => {
      const x = 200 + i * 340, y = 1010;
      const c = box("cta-item", x, y, 320, 560, { background: "rgba(255,255,255,.96)", borderRadius: "40px", boxShadow: "0 26px 50px rgba(0,0,0,.5)" }, "", g);
      img(it.src, { left: "4%", top: "4%", width: "92%", height: "62%", objectFit: "contain" }, c);
      div("", TXT(46, INK, { left: 0, top: "72%", width: "100%", whiteSpace: "normal", padding: "0 14px", boxSizing: "border-box" }), it.name, c);
      box("", 58, 54, 96, 96, TXT(66, "#fff", { background: it.color || RED, borderRadius: "50%", paddingTop: "12px", boxSizing: "border-box" }), it.n, c);
      from(c, { y: 900, rotation: 18 * (i - 1), scale: 0.5 }, { y: 0, rotation: 3 * (i - 1), scale: 1, duration: 0.6, ease: "back.out(1.5)" }, b.t0 + 0.55 + i * 0.22);
      tl.to(c, { y: -18, rotation: 0, duration: 0.7, ease: "sine.inOut", yoyo: true, repeat: 5 }, b.t0 + 1.3 + i * 0.1);
    });
    const chip = box("chip", 540, 1390, 900, 120, TXT(70, INK, { background: YEL, borderRadius: "30px", paddingTop: "22px", boxSizing: "border-box" }), b.chip, g);
    from(chip, { scale: 0, rotation: 8 }, { scale: 1, rotation: -2, duration: 0.5, ease: "elastic.out(1,0.55)" }, b.t0 + 1.4);
    tl.to(chip, { scale: 1.05, duration: 0.5, ease: "sine.inOut", yoyo: true, repeat: 5 }, b.t0 + 2);
    return g;
  },

  slam(b) {
    /* one huge keyword over the speaker (LAUT, FALSCH ...) */
    const g = div("scene", { left: 0, top: 0, width: W + "px", height: H + "px", overflow: "hidden" });
    show(g, b.t0, b.t1);
    const w = box("slam", 540, b.y || 700, 1040, 320, TXT(b.size || 250, b.color || "#fff", { fontFamily: "'Anton',sans-serif", letterSpacing: "4px", webkitTextStroke: "14px " + INK, paintOrder: "stroke fill", textShadow: "0 18px 0 rgba(0,0,0,.5)" }), b.text, g);
    from(w, { scale: 5, rotation: -10, autoAlpha: 0 }, { scale: 1, rotation: b.rot || -4, autoAlpha: 1, duration: 0.28, ease: "power4.out" }, b.t0);
    shake(b.t0 + 0.2, b.amp || 22, 0.3);
    tl.to(w, { scale: 1.06, duration: 0.4, ease: "sine.inOut", yoyo: true, repeat: 1 }, b.t0 + 0.5);
    tl.to(w, { autoAlpha: 0, scale: 1.5, duration: 0.3, ease: "power2.in" }, b.t1 - 0.32);
    return g;
  },

  facts(b) {
    const g = scene(b.t0, b.t1, b.plate || PLAN.assets.dark);
    const hd = box("hd", 540, 260, 980, 150, TXT(96, YEL, { fontFamily: "'Anton',sans-serif", letterSpacing: "2px" }), b.title, g);
    from(hd, { y: -300, autoAlpha: 0 }, { y: 0, autoAlpha: 1, duration: 0.45, ease: "back.out(1.6)" }, b.t0 + 0.05);
    if (b.img) {
      const h = box("prod", 540, 780, 820, 820, {}, "", g);
      const pic = img(b.img, { left: 0, top: 0, width: "100%", height: "100%", objectFit: "contain", filter: "drop-shadow(0 30px 28px rgba(0,0,0,.6))" }, h);
      from(h, { scale: 0.3, rotation: -40, autoAlpha: 0, y: 500 }, { scale: 1, rotation: -4, autoAlpha: 1, y: 0, duration: 0.8, ease: "back.out(1.3)" }, b.t0 + 0.2);
      tl.to(h, { y: -20, rotation: 3, duration: 1.0, ease: "sine.inOut", yoyo: true, repeat: Math.max(1, Math.floor((b.t1 - b.t0) / 1.0)) }, b.t0 + 1.0);
      tl.to(h, { x: -800, rotation: -30, autoAlpha: 0, duration: 0.5, ease: "power2.in" }, b.t1 - 0.5);
    }
    (b.items || []).forEach((it, i) => {
      const n = b.items.length, cw = n >= 4 ? 250 : 320, sp = n >= 4 ? 262 : 340, y = 1400;
      const x = 540 - ((n - 1) * sp) / 2 + i * sp;
      const c = box("fact", x, y, cw, 300, { background: it.color || "#fff", borderRadius: "36px", boxShadow: "0 18px 0 rgba(0,0,0,.45)" }, "", g);
      div("", TXT(n >= 4 ? 84 : 110, it.fg || INK, { left: 0, top: "30px", width: "100%", fontFamily: "'Anton',sans-serif", letterSpacing: "0" }), it.big, c);
      div("", TXT(n >= 4 ? 38 : 44, it.fg || INK, { left: 0, top: "170px", width: "100%", whiteSpace: "normal", padding: "0 12px", boxSizing: "border-box" }), it.small, c);
      const t = b.t0 + (it.dt !== undefined ? it.dt : 0.9 + i * 0.28);
      from(c, { y: 600, scale: 0.4, rotation: 14 * (i - 1) }, { y: 0, scale: 1, rotation: 2 * (i - 1), duration: 0.55, ease: "back.out(1.7)" }, t);
      tl.to(c, { y: 700, autoAlpha: 0, duration: 0.4, ease: "power2.in" }, b.t1 - 0.42);
    });
    (b.logos || []).forEach(l => logoSticker(g, l.src, l.x, l.y, l.w, b.t0 + l.dt, b.t1, l.rot));
    return g;
  },
};

/* ---------------------------------------------------------------- captions + emoji */
function captions(words, y) {
  const g = div("caps", { left: 0, top: 0, width: W + "px", height: H + "px", overflow: "hidden" });
  g.style.zIndex = 50;
  const groups = [];
  let cur = [];
  words.forEach((w, i) => {
    cur.push(w);
    const last = i === words.length - 1;
    if (cur.length >= 3 || /[.?!,]$/.test(w.w) || last || (words[i + 1].s - w.e) > 0.5) { groups.push(cur); cur = []; }
  });
  groups.forEach(grp => {
    const t0 = grp[0].s, t1 = Math.max(grp[grp.length - 1].e + 0.12, t0 + 0.35);
    const row = box("capgrp", 540, y, 1040, 150, { whiteSpace: "nowrap", textAlign: "center" }, "", g);
    const est = grp.reduce((a, w) => a + w.w.length, 0) * 104 * 0.5 + grp.length * 30;
    if (est > 980) gsap.set(row, { scale: 980 / est });
    gsap.set(row, { autoAlpha: 0 });
    const spans = grp.map(w => {
      const s = document.createElement("span");
      s.textContent = w.w.replace(/[.,?!]+$/, "").toUpperCase() + " ";
      Object.assign(s.style, { display: "inline-block", fontFamily: "'Anton',sans-serif", fontSize: "104px", color: w.hot ? YEL : "#fff", webkitTextStroke: "11px " + INK, paintOrder: "stroke fill", textShadow: "0 8px 0 rgba(0,0,0,.45)", margin: "0 8px" });
      row.appendChild(s);
      return s;
    });
    tl.set(row, { autoAlpha: 1 }, t0);
    tl.set(row, { autoAlpha: 0 }, t1);
    spans.forEach((s, i) => from(s, { scale: 0.5, y: 40, autoAlpha: 0 }, { scale: 1, y: 0, autoAlpha: 1, duration: 0.18, ease: "back.out(2.2)" }, grp[i].s));
  });
  return g;
}

/* ---------------------------------------------------------------- build */
const emojiLayer = div("emojis", { left: 0, top: 0, width: W + "px", height: H + "px", overflow: "hidden" });
emojiLayer.style.zIndex = 40;
PLAN.beats.forEach(b => { const g = SCENES[b.type](b); g.style.zIndex = b.z || 10; });
(PLAN.wipes || []).forEach(t => wipe(t.t, t.color));
PLAN.emoji.forEach(e => emojiSticker(emojiLayer, e));
if (PLAN.captions) captions(PLAN.words, PLAN.captionY || 1500);
tl.set({}, {}, PLAN.duration);
window.__timelines = window.__timelines || {};
/* workers seek to arbitrary frames: run the whole timeline once, in order, so every tween has cached its true
   start values (a 'to' tween must never start from the state of a jump). Registered synchronously: a worker
   must always find the timeline when the page is loaded (pictures created here delay the load event). */
tl.seek(PLAN.duration);
tl.seek(0);
window.__timelines["gs"] = tl;
{
  const q = new URLSearchParams(location.search);
  if (q.has("t")) tl.seek(parseFloat(q.get("t")));  /* debug: index.html?t=10.7 shows that moment */
}
