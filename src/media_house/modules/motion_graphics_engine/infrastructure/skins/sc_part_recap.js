/* sc_part_recap: the "previously" recap of a sequel, one fixed graphic. Spec + 1 image (the previous
   part's thumbnail): {from?, to?, title?, sub?, span?, ins?, thumb?, tail?, hole?: [x, y, w], marks?: [[s, t]]}
   Over the sequel's picture: a VHS rewind covers the cut (`ins` s), the dark channel ground shows
   the previous part's thumbnail slamming in and slowly zooming beside its name ("TEIL 1", title,
   sub line, a rewinding timeline), then the ground opens a rounded window (`hole`) onto the
   recap clip playing beneath it (the previous part's excerpt, placed in that window by the
   recap clip), with a name chip and a running timecode.  At the end the window grows past the
   frame, which hands the picture back to the sequel, and the new part's name slams in.
   `marks` = [[seconds after the window opens, second of the previous part shown then]]: the
   running timecode jumps to each cut's true moment in the previous part.
   Local time 0 = the start of the graphic; the recap clip starts at `ins`, shows black for
   `thumb` s (hidden by the ground), then the excerpt.  Built for the 16:9 frame; opaque only
   where it paints, so the window and the end show the footage underneath. */
SKINS.sc_part_recap = (P, K, tl) => {
  const S = UI.spec, T = UI.T, F = UI.F, d = P.duration;
  const from = String(S.from || "TEIL 1").toUpperCase(), to = String(S.to || "TEIL 2").toUpperCase();
  const title = String(S.title || "").toUpperCase(), sub = String(S.sub || "");
  const span = Number(S.span) > 0 ? Math.round(Number(S.span)) : 525;
  const ins = Math.min(Math.max(Number(S.ins) || 1.0, 0.5), d / 4);
  const thumb = Math.min(Math.max(Number(S.thumb) || 3.2, 1.5), d / 2);
  const tail = Math.min(Math.max(Number(S.tail) || 1.4, 0.9), d / 3);
  const hole = Array.isArray(S.hole) && S.hole.length === 3 ? S.hole.map(Number) : [330, 110, 1260];
  const hx = hole[0], hy = hole[1], hw = hole[2], hh = Math.round((hw * 9) / 16);
  const tHole = ins + thumb, tEnd = d - tail;
  const GROUND = "#0b0c0e";
  const SPLIT = "-7px 0 rgba(255,40,70,.75), 7px 0 rgba(40,200,255,.75)";
  const tc = (s) => { s = Math.max(0, Math.round(s)); const p = (n) => String(n).padStart(2, "0"); return p(Math.floor(s / 60)) + ":" + p(s % 60); };
  const root = UI.full().g;

  /* ---- the dark channel ground (grid + ember glow), covers the sequel while the thumbnail shows ---- */
  const ground = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0,
    background: "radial-gradient(ellipse at 50% 38%, #23252B 0, #15161A 55%, #0B0C0E 100%)" }, root);
  UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0.07,
    backgroundImage: "linear-gradient(#fff 1px, transparent 1px), linear-gradient(90deg, #fff 1px, transparent 1px)", backgroundSize: "64px 64px" }, ground);
  UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0.26,
    background: "radial-gradient(ellipse 70% 38% at 50% 108%, #FF6A1A 0, rgba(255,106,26,.35) 45%, rgba(0,0,0,0) 100%)" }, ground);
  /* sparks rising from the floor like the channel's fire plate: fixed seeds, no randomness */
  let seed = 7;
  const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
  for (let i = 0; i < 44; i++) {
    const size = 3 + Math.round(rnd() * 5), x = Math.round(rnd() * 1900), rise = 500 + Math.round(rnd() * 650);
    const t0 = Math.max(0, ins - 0.4) + rnd() * 2.4, life = 1.2 + rnd() * 1.6, sway = (rnd() - 0.5) * 120;
    const sp = UI.el({ left: x + "px", top: "1080px", width: size + "px", height: size + "px", borderRadius: "50%", opacity: 0,
      background: rnd() > 0.35 ? "#FFB347" : "#FF6A1A", boxShadow: "0 0 " + (size * 3) + "px rgba(255,140,40,.85)" }, ground);
    tl.fromTo(sp, { y: 0, x: 0, opacity: 0 }, { y: -rise, x: sway, opacity: 0.95, duration: life * 0.35, ease: "power1.out", immediateRender: false }, t0);
    tl.to(sp, { y: -rise - 160, x: sway * 1.6, opacity: 0, duration: life * 0.65, ease: "power1.in" }, t0 + life * 0.35);
  }
  tl.set(ground, { opacity: 0 }, 0);
  tl.fromTo(ground, { opacity: 0 }, { opacity: 1, duration: 0.25, ease: "power2.in", immediateRender: false }, Math.max(0, ins - 0.3));
  /* the ground keeps its grid and sparks while the window is open: it is cut by a rounded hole
     (clip-path, evenodd) that opens at `tHole` and grows past the frame at the end */
  const hole4 = { x: hx, y: hy, w: hw, h: hh, r: 26 };
  const pathFor = (o) => {
    const r = Math.min(o.r, o.w / 2, o.h / 2);
    return `path(evenodd, "M0 0H1920V1080H0Z M${o.x + r} ${o.y}H${o.x + o.w - r}A${r} ${r} 0 0 1 ${o.x + o.w} ${o.y + r}V${o.y + o.h - r}A${r} ${r} 0 0 1 ${o.x + o.w - r} ${o.y + o.h}H${o.x + r}A${r} ${r} 0 0 1 ${o.x} ${o.y + o.h - r}V${o.y + r}A${r} ${r} 0 0 1 ${o.x + r} ${o.y}Z")`;
  };
  tl.set(ground, { clipPath: "none" }, 0);

  /* ---- 1. the VHS rewind over the cut ---- */
  const veil = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", background: "#08090c", opacity: 0 }, root);
  UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0.35,
    background: "repeating-linear-gradient(0deg, rgba(255,255,255,.07) 0px, rgba(255,255,255,.07) 2px, transparent 2px, transparent 6px)" }, veil);
  tl.fromTo(veil, { opacity: 0 }, { opacity: 1, duration: Math.max(0.2, ins - 0.05), ease: "power2.in", immediateRender: false }, 0);
  tl.to(veil, { opacity: 0, duration: 0.25, ease: "none" }, ins + 0.05);
  [[90, 70], [310, 40], [470, 110], [690, 50], [860, 90]].forEach(([y, h], i) => {
    const b = UI.el({ left: "0px", top: y + "px", width: "1920px", height: h + "px", opacity: 0,
      background: `linear-gradient(180deg, transparent, rgba(255,255,255,${0.16 + 0.03 * i}) 45%, rgba(255,255,255,.04) 80%, transparent)` }, root);
    tl.set(b, { opacity: 1 }, 0.04 * i);
    tl.fromTo(b, { y: -240 }, { y: 1200, duration: Math.max(0.3, ins - 0.04 * i), ease: "none", immediateRender: false }, 0.04 * i);
    tl.set(b, { opacity: 0 }, ins + 0.02);
  });
  const rbadge = UI.el({ left: "460px", top: "440px", width: "1000px", height: "200px", opacity: 0 }, root);
  UI.text(rbadge, "◀◀ " + from, { left: "0px", top: "0px", width: "1000px", textAlign: "center", fontSize: "120px", color: "#f4f4f6", letterSpacing: "0.06em", textShadow: SPLIT });
  const rtc = UI.text(rbadge, tc(span), { left: "0px", top: "140px", width: "1000px", textAlign: "center", fontSize: "44px", color: T.accent, letterSpacing: "0.18em" });
  tl.set(rbadge, { opacity: 1 }, 0.12);
  tl.set(rbadge, { opacity: 0 }, ins + 0.05);
  const run = { v: span };
  tl.fromTo(run, { v: span }, { v: 0, duration: Math.max(0.3, ins - 0.15), ease: "power2.in", immediateRender: false, onUpdate: () => { rtc.textContent = tc(run.v); } }, 0.12);

  /* ---- 2. the previous part: thumbnail card beside its name ---- */
  const card = UI.el({ left: "110px", top: "250px", width: "1000px", height: "563px", borderRadius: "18px", overflow: "hidden", opacity: 0,
    border: "9px solid #fff", boxSizing: "border-box", boxShadow: "0 30px 70px rgba(0,0,0,.6)" }, root);
  const pic = UI.el({ left: "0px", top: "0px", width: "982px", height: "545px", objectFit: "cover" }, card, "img");
  if ((P.images || [])[0]) pic.src = P.images[0];
  tl.set(card, { opacity: 0 }, 0);
  tl.fromTo(card, { opacity: 0, scale: 1.45, rotation: -9 }, { opacity: 1, scale: 1, rotation: -2.5, duration: 0.6, ease: "expo.out", immediateRender: false }, ins);
  tl.fromTo(pic, { scale: 1 }, { scale: 1.08, duration: thumb + 0.2, ease: "none", immediateRender: false }, ins);
  tl.to(card, { x: -260, opacity: 0, duration: 0.45, ease: "power3.in" }, tHole - 0.1);
  const col = [];
  const kick = UI.label(root, "Rückblick · so fing es an", 1170, 292, { size: 24, color: T.ink2 }); col.push(kick);
  const big = UI.text(root, from, { left: "1160px", top: "322px", fontFamily: F.black, fontSize: "210px", color: T.ink, letterSpacing: "0.02em" }); col.push(big);
  const bar = UI.el({ left: "1170px", top: "566px", width: "380px", height: "10px", borderRadius: "5px", background: T.accent, transformOrigin: "0 50%" }, root); col.push(bar);
  const tSize = title ? UI.fitSize(title, 690, 56, 30, F.black) : 0;
  if (title) col.push(UI.text(root, title, { left: "1170px", top: "606px", fontFamily: F.black, fontSize: tSize + "px", color: T.ink }));
  if (sub) col.push(UI.text(root, sub, { left: "1170px", top: (title ? 606 + Math.round(tSize * 1.25) : 606) + "px", fontFamily: F.regular, fontSize: "30px", color: T.ink2 }));
  col.forEach((c, i) => {
    tl.set(c, { opacity: 0 }, 0);
    tl.fromTo(c, { opacity: 0, y: 22 }, { opacity: 1, y: 0, duration: 0.5, ease: "expo.out", immediateRender: false }, ins + 0.25 + 0.09 * i);
    tl.to(c, { opacity: 0, y: -18, duration: 0.35, ease: "power2.in" }, tHole - 0.2);
  });
  tl.fromTo(bar, { scaleX: 0 }, { scaleX: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, ins + 0.45);
  /* a rewinding timeline under it all */
  const lineY = 930;
  const rail = UI.el({ left: "240px", top: lineY + "px", width: "1440px", height: "4px", borderRadius: "2px", background: "rgba(255,255,255,.2)", opacity: 0 }, root);
  const dot = UI.el({ left: "1664px", top: (lineY - 10) + "px", width: "24px", height: "24px", borderRadius: "12px", background: T.accent, boxShadow: "0 0 24px rgba(244,222,25,.7)", opacity: 0 }, root);
  const tl0 = UI.text(root, "00:00", { left: "150px", top: (lineY - 16) + "px", fontSize: "30px", color: T.ink2, opacity: 0 });
  const tl1 = UI.text(root, tc(span), { left: "1710px", top: (lineY - 16) + "px", fontSize: "30px", color: T.ink2, opacity: 0 });
  [rail, dot, tl0, tl1].forEach((e) => { tl.set(e, { opacity: 0 }, 0); tl.fromTo(e, { opacity: 0 }, { opacity: 1, duration: 0.4, immediateRender: false }, ins + 0.5); tl.to(e, { opacity: 0, duration: 0.3 }, tHole - 0.2); });
  tl.fromTo(dot, { x: 0 }, { x: -1424, duration: Math.max(0.5, thumb - 0.7), ease: "power2.inOut", immediateRender: false }, ins + 0.55);

  /* ---- 3. the window onto the recap clip ---- */
  const win = UI.el({ left: hx + "px", top: hy + "px", width: hw + "px", height: hh + "px", borderRadius: "26px", opacity: 0,
    boxSizing: "border-box", border: `4px solid ${T.accent}`, boxShadow: "0 0 70px rgba(244,222,25,.28)" }, root);
  const syncHole = () => {
    ground.style.clipPath = pathFor(hole4);
    Object.assign(win.style, { left: hole4.x + "px", top: hole4.y + "px", width: hole4.w + "px", height: hole4.h + "px",
      borderRadius: Math.min(hole4.r, hole4.w / 2, hole4.h / 2) + "px" });
  };
  tl.set(win, { opacity: 0 }, 0);
  tl.set(win, { opacity: 1 }, tHole);
  tl.fromTo(hole4, { x: hx + hw * 0.14, y: hy + hh * 0.14, w: hw * 0.72, h: hh * 0.72, r: 26 },
    { x: hx, y: hy, w: hw, h: hh, r: 26, duration: 0.65, ease: "expo.out", immediateRender: false, onUpdate: syncHole }, tHole);
  const chip = UI.chip(root, from, hx, hy - 66, { size: 24 });
  const rec = UI.text(root, "◀◀ RÜCKBLICK", { left: (hx + chip._w + 26) + "px", top: (hy - 60) + "px", fontSize: "26px", color: T.ink2, letterSpacing: "0.16em" });
  const clock = UI.text(root, "00:02", { left: (hx + hw - 160) + "px", top: (hy + hh + 26) + "px", width: "160px", textAlign: "right", fontSize: "34px", color: T.accent, letterSpacing: "0.1em" });
  const ttl = title ? UI.text(root, title, { left: hx + "px", top: (hy + hh + 24) + "px", fontFamily: F.black, fontSize: "40px", color: T.ink }) : null;
  [chip, rec, clock, ttl].filter(Boolean).forEach((e, i) => {
    tl.set(e, { opacity: 0 }, 0);
    tl.fromTo(e, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.45, ease: "expo.out", immediateRender: false }, tHole + 0.3 + 0.07 * i);
    tl.to(e, { opacity: 0, duration: 0.25 }, tEnd - 0.4);
  });
  const marks = Array.isArray(S.marks) ? S.marks.map((m) => [Number(m[0]), Number(m[1])]).filter((m) => isFinite(m[0]) && isFinite(m[1])) : [];
  const span2 = Math.max(0.5, tEnd - tHole - 0.8);
  const ex = { v: 0 };
  if (marks.length) {
    clock.textContent = tc(marks[0][1]);
    tl.fromTo(ex, { v: 0 }, { v: span2, duration: span2, ease: "none", immediateRender: false, onUpdate: () => {
      let cur = marks[0][1]; for (const m of marks) if (m[0] <= ex.v + 0.3) cur = m[1]; clock.textContent = tc(cur); } }, tHole + 0.3);
  } else {
    tl.fromTo(ex, { v: 2 }, { v: 8, duration: span2, ease: "none", immediateRender: false, onUpdate: () => { clock.textContent = tc(ex.v); } }, tHole + 0.3);
  }

  /* ---- 4. hand the picture back: the window grows past the frame, the new part's name slams in ---- */
  tl.fromTo(hole4, { x: hx, y: hy, w: hw, h: hh, r: 26 },
    { x: -320, y: -180, w: 2560, h: 1440, r: 70, duration: 0.8, ease: "power3.in", immediateRender: false, onUpdate: syncHole }, tEnd - 0.45);
  tl.set(win, { opacity: 0 }, tEnd + 0.3);
  tl.to(ground, { opacity: 0, duration: 0.2, ease: "none" }, tEnd + 0.2);
  const fwd = UI.el({ left: "460px", top: "440px", width: "1000px", height: "200px", opacity: 0 }, root);
  UI.text(fwd, to + " ▶", { left: "0px", top: "0px", width: "1000px", textAlign: "center", fontSize: "132px", color: "#f4f4f6", letterSpacing: "0.06em", textShadow: SPLIT });
  tl.set(fwd, { opacity: 1 }, tEnd - 0.05);
  tl.fromTo(fwd, { scale: 1.4 }, { scale: 1, duration: 0.3, ease: "expo.out", immediateRender: false }, tEnd - 0.05);
  tl.to(fwd, { opacity: 0, duration: Math.min(0.3, tail * 0.3), ease: "power2.in" }, d - Math.min(0.32, tail * 0.3));
};
