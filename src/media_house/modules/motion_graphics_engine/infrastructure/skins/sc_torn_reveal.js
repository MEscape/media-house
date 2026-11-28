/* sc_torn_reveal: a photo (or a line of text) on a torn paper strip, taped beside the speaker.
   Spec + 0..1 image: {label, sub?, credit?, beats?}
   The picture sits on white paper with a torn top and bottom edge (a fixed, seeded tear; even
   width, no fringe), two pieces of clear tape hold it.  The label sits on a second torn strip
   that is taped over its lower edge.  Without a picture the label strip is set larger and alone.
   The paper slides in and settles, the tape presses on, the label strip tears in on the impact. */
SKINS.sc_torn_reveal = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const rnd = K.rng((P.seed || 7) * 31 + 5);
  const has = (v) => v != null && String(v).trim() !== "";
  const img = !!(P.images || [])[0];
  const wrap = (s, size, fam, maxW) => {
    const words = String(s).split(/\s+/).filter(Boolean), out = []; let cur = "";
    for (const w of words) { const nx = cur ? cur + " " + w : w; if (cur && UI.measure(nx, size, fam) > maxW) { out.push(cur); cur = w; } else cur = nx; }
    if (cur) out.push(cur); return out;
  };
  const ell = (s, size, fam, w) => { let x = String(s); if (UI.measure(x, size, fam) <= w) return x; while (x.length > 1 && UI.measure(x + "…", size, fam) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; };
  /* a torn edge: polygon points along the top (y 0..amp) and bottom of a w x h sheet */
  const torn = (w, h, amp, top, bottom) => {
    const pts = [];
    const edge = (y0, dir) => { const out = []; for (let x = 0; x <= w; x += 10 + rnd() * 14) out.push([Math.min(x, w), y0 + dir * rnd() * amp]); out.push([w, y0 + dir * rnd() * amp]); return out; };
    (top ? edge(0, 1) : [[0, 0], [w, 0]]).forEach((p) => pts.push(p));
    (bottom ? edge(h, -1).reverse() : [[w, h], [0, h]]).forEach((p) => pts.push(p));
    return "polygon(" + pts.map((p) => `${p[0].toFixed(1)}px ${p[1].toFixed(1)}px`).join(",") + ")";
  };
  const W = 560;
  const photoW = 500, photoH = img ? 400 : 0, pp = 14;
  const label = String(S.label || "").trim();
  const labW = img ? 440 : 500, labPad = 26;
  const ls = img ? 34 : 46;
  let size = ls, lines = wrap(label, size, UI.F.bold, labW - labPad * 2);
  while (size > 22 && lines.length > 2) { size -= 2; lines = wrap(label, size, UI.F.bold, labW - labPad * 2); }
  if (lines.length > 2) { lines = [lines[0], lines.slice(1).join(" ")]; }
  lines = lines.map((l) => ell(l, size, UI.F.bold, labW - labPad * 2));
  const lh = Math.round(size * 1.18), subS = img ? 21 : 24;
  const labH = 30 + lines.length * lh + (has(S.sub) ? subS * 1.5 + 6 : 0) + 30;
  const credH = has(S.credit) ? 40 : 0;
  const H = (img ? photoH + pp * 2 - 34 : 0) + labH + credH + 40;
  const R = UI.room(W, H), G = R.g;
  const tilt = P.side === "left" ? 1.8 : -1.8;

  let sheet = null, tapes = [];
  if (img) {
    sheet = UI.el({ left: (W - photoW - pp * 2) / 2 + "px", top: "16px", width: (photoW + pp * 2) + "px", height: (photoH + pp * 2) + "px",
      filter: "drop-shadow(0 18px 26px rgba(0,0,0,.45)) drop-shadow(0 2px 4px rgba(0,0,0,.25))", transformOrigin: "50% 30%" }, G);
    const paper = UI.el({ left: "0px", top: "0px", width: (photoW + pp * 2) + "px", height: (photoH + pp * 2) + "px", background: L.card,
      clipPath: torn(photoW + pp * 2, photoH + pp * 2, 9, true, true) }, sheet);
    const ph = UI.el({ left: pp + "px", top: (pp + 6) + "px", width: photoW + "px", height: (photoH - 12) + "px" }, paper, "img");
    ph.style.objectFit = "cover"; ph.src = P.images[0];
    tapes = [[-10, 2, -32], [photoW + pp * 2 - 110, 0, 28]].map(([x, y, r]) => UI.el({ left: x + "px", top: (y - 14) + "px", width: "120px", height: "36px",
      background: "rgba(255,255,255,.55)", boxShadow: "0 2px 6px rgba(0,0,0,.16)", transform: `rotate(${r}deg)` }, sheet));
  }
  const ly = img ? 16 + photoH + pp * 2 - 34 : 16;
  const strip = UI.el({ left: (W - labW) / 2 + (img ? 18 : 0) + "px", top: ly + "px", width: labW + "px", height: labH + "px",
    filter: "drop-shadow(0 12px 18px rgba(0,0,0,.42))", transformOrigin: "0% 50%" }, G);
  const sp = UI.el({ left: "0px", top: "0px", width: labW + "px", height: labH + "px", background: L.card, clipPath: torn(labW, labH, 7, true, true) }, strip);
  const textEls = lines.map((l, i) => UI.text(sp, l, { left: labPad + "px", top: (30 + i * lh) + "px", fontSize: size + "px", lineHeight: lh + "px", color: L.ink, letterSpacing: "-0.01em" }));
  if (has(S.sub)) {
    const st = String(S.sub).trim(), ssz = UI.fitSize(st, labW - labPad * 2, subS, 15, UI.F.regular);
    textEls.push(UI.text(sp, ell(st, ssz, UI.F.regular, labW - labPad * 2), { left: labPad + "px", top: (30 + lines.length * lh + 6) + "px", fontSize: ssz + "px",
      fontFamily: UI.F.regular, color: L.ink2 }));
  }
  /* the accent: a short bar on the strip's left edge */
  const bar = UI.el({ left: "0px", top: "30px", width: "6px", height: (lines.length * lh) + "px", background: T.accent }, sp);
  const stape = UI.el({ left: (labW - 70) + "px", top: "-12px", width: "100px", height: "32px", background: "rgba(255,255,255,.55)",
    boxShadow: "0 2px 6px rgba(0,0,0,.16)", transform: "rotate(18deg)" }, strip);
  let cred = null;
  if (credH) {
    const ct = String(S.credit).trim(), cs = UI.fitSize(ct, W - 40, 17, 13, UI.F.regular);
    cred = UI.text(G, ell(ct, cs, UI.F.regular, W - 40), { left: "20px", top: (ly + labH + 18) + "px", width: (W - 40) + "px", textAlign: "center",
      fontSize: cs + "px", fontFamily: UI.F.regular, color: T.ink2, textShadow: "0 1px 10px rgba(0,0,0,.6)" });
  }

  /* choreography */
  const dx = P.side === "left" ? -50 : 50;
  if (sheet) {
    tl.set(sheet, { opacity: 0, x: dx, rotation: tilt * 3 }, 0);
    tl.to(sheet, { opacity: 1, duration: 0.25, ease: "power2.out" }, t.inAt);
    tl.to(sheet, { x: 0, rotation: tilt, duration: 0.7, ease: "expo.out" }, t.inAt);
    tapes.forEach((tp, i) => { tl.set(tp, { opacity: 0 }, 0); tl.fromTo(tp, { opacity: 0, scale: 1.12 }, { opacity: 1, scale: 1, duration: 0.3, ease: "expo.out", immediateRender: false }, t.inAt + 0.35 + i * 0.1); });
  }
  const la = img ? Math.max(t.inAt + 0.4, t.imp - 0.1) : t.inAt;
  tl.set(strip, { opacity: 0, rotation: -tilt }, 0);
  tl.set(strip, { opacity: 1 }, la);
  tl.fromTo(strip, { scaleX: 0.0, x: -8 }, { scaleX: 1, x: 0, duration: 0.6, ease: "expo.out", immediateRender: false }, la);
  textEls.forEach((e, i) => UI.enter(tl, e, la + 0.2 + i * 0.07, "rise", { d: 0.45, dy: 8 }));
  UI.enter(tl, bar, la + 0.25, "maskUp", { d: 0.4 });
  tl.set(stape, { opacity: 0 }, 0);
  tl.fromTo(stape, { opacity: 0, scale: 1.12 }, { opacity: 1, scale: 1, duration: 0.3, ease: "expo.out", immediateRender: false }, la + 0.45);
  if (cred) UI.enter(tl, cred, la + 0.4, "rise", { d: 0.45, dy: 6 });
  const f0 = t.inAt + 1;
  if (sheet && t.exitAt - f0 > 0.8) tl.to(sheet, { y: -4, duration: t.exitAt - f0, ease: "sine.inOut" }, f0);
  if (sheet) UI.leave(tl, sheet, { dy: -12 });
  UI.leave(tl, strip, { dy: -8 });
  if (cred) UI.leave(tl, cred);
};
