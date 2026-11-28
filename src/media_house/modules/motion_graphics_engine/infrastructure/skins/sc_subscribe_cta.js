/* sc_subscribe_cta: a subscribe / bell / like call to action low in the frame (channel design,
   no platform look).  Spec: {label, done?, channel?, sub?, bell?, like?, beats?: [subscribe, bell, like]}
   A dark bar: channel initials + name (+ sub line), the subscribe key in the accent, a bell key and
   a like key.  A cursor clicks them in turn on the beats: the subscribe key settles to a quiet
   "done" state with a check, the bell and the thumb fill.  bell / like: false drops the key. */
SKINS.sc_subscribe_cta = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const label = String(S.label == null ? "" : S.label).trim() || "Abonnieren";
  const done = S.done != null && String(S.done).trim() ? String(S.done).trim() : label;
  const channel = S.channel != null ? String(S.channel).trim() : "";
  const sub = S.sub != null ? String(S.sub).trim() : "";
  const hasBell = S.bell !== false, hasLike = S.like !== false;
  const fit1 = (s, size, fam, w, sp) => { let x = String(s); while (x.length > 1 && UI.measure(x, size, fam, sp) > w) x = x.slice(0, -2) + "…"; return x; };
  const ico = (parent, d, x, y, size, color) => {
    const sv = K.svgBox(size, size, parent, { left: x + "px", top: y + "px" });
    const p = K.svg("path", { d, fill: "rgba(255,255,255,0)", stroke: color, "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round",
      transform: `scale(${size / 24})`, "vector-effect": "non-scaling-stroke" }, sv.svg);
    return { box: sv.box, path: p };
  };
  const BELL = "M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15zM10 20.5a2 2 0 0 0 4 0";
  const THUMB = "M7.5 10.5v9h-3v-9zM7.5 10.5l4-7c1.6 0 2.6 1.1 2.3 2.7l-.7 3.8h5.4a2 2 0 0 1 2 2.4l-1.3 6.2a2.4 2.4 0 0 1-2.4 1.9H7.5";

  /* row layout (design units), centred in the band */
  const BW = 1690, BH = 238, h = 104, pad = 16, kd = 72, gap = 16;
  const av = 72, nameMax = 420;
  const nSize = channel ? UI.fitSize(channel, nameMax, 28, 20, UI.F.bold) : 0;
  const nameW = channel ? Math.min(nameMax, Math.max(UI.measure(channel, nSize, UI.F.bold), sub ? UI.measure(sub, 20, UI.F.regular) : 0)) : 0;
  const keyFs = 24, keyW = Math.ceil(Math.max(UI.measure(label.toUpperCase(), keyFs, UI.F.bold, 0.08), UI.measure(done.toUpperCase(), keyFs, UI.F.bold, 0.08) + 34)) + 64;
  const subKeyW = Math.min(keyW, 460);
  const w = pad + (channel ? av + 18 + nameW + 36 : 8) + subKeyW + (hasBell ? gap + kd : 0) + (hasLike ? gap + kd : 0) + pad + 8;
  const R = UI.room(BW, BH, "center", "bottom"), G = R.g;
  const x0 = Math.round((BW - w) / 2), y0 = BH - h - 18;
  const bar = UI.panel(G, x0, y0, w, h, { r: h / 2 });
  let x = pad;
  const parts = [];
  if (channel) {
    const ini = channel.split(/\s+/).filter(Boolean).slice(0, 2).map((s) => Array.from(s)[0].toUpperCase()).join("");
    const a = UI.el({ left: x + "px", top: (h - av) / 2 + "px", width: av + "px", height: av + "px", borderRadius: "50%", background: T.raised, border: `1px solid ${T.line}`, boxSizing: "border-box" }, bar);
    UI.text(a, ini, { left: "0px", top: "0px", width: (av - 2) + "px", lineHeight: (av - 2) + "px", textAlign: "center", fontSize: "26px", color: T.ink });
    const nb = UI.el({ left: (x + av + 18) + "px", top: "0px", width: nameW + "px", height: h + "px" }, bar);
    UI.text(nb, fit1(channel, nSize, UI.F.bold, nameW + 1), { left: "0px", top: (sub ? 20 : (h - 38) / 2) + "px", lineHeight: "38px", fontSize: nSize + "px" });
    if (sub) UI.text(nb, fit1(sub, 20, UI.F.regular, nameW + 1), { left: "0px", top: "58px", lineHeight: "26px", fontSize: "20px", fontFamily: UI.F.regular, color: T.ink3, fontVariantNumeric: "tabular-nums" });
    parts.push(a, nb);
    x += av + 18 + nameW + 36;
  } else x += 8;
  const kh = kd;
  const sk = UI.el({ left: x + "px", top: (h - kh) / 2 + "px", width: subKeyW + "px", height: kh + "px", borderRadius: kh / 2 + "px", background: T.accent, overflow: "hidden" }, bar);
  const skA = UI.text(sk, fit1(label.toUpperCase(), keyFs, UI.F.bold, subKeyW - 40, 0.08), { left: "0px", top: "0px", width: subKeyW + "px", lineHeight: kh + "px", textAlign: "center",
    fontSize: keyFs + "px", letterSpacing: "0.08em", color: "#111" });
  const skB = UI.el({ left: "0px", top: "0px", width: subKeyW + "px", height: kh + "px", opacity: 0 }, sk);
  const dTxt = fit1(done.toUpperCase(), keyFs, UI.F.bold, subKeyW - 80, 0.08), dW = UI.measure(dTxt, keyFs, UI.F.bold, 0.08) + 34;
  UI.icon(skB, "check", (subKeyW - dW) / 2, (kh - 24) / 2, 24, T.ink, 2.6);
  UI.text(skB, dTxt, { left: ((subKeyW - dW) / 2 + 34) + "px", top: "0px", lineHeight: kh + "px", fontSize: keyFs + "px", letterSpacing: "0.08em", color: T.ink });
  parts.push(sk);
  const clicks = [[x + subKeyW / 2, y0 + h / 2]];
  x += subKeyW;
  const round = (d) => {
    x += gap;
    const k = UI.el({ left: x + "px", top: (h - kd) / 2 + "px", width: kd + "px", height: kd + "px", borderRadius: "50%", background: T.raised, border: `1px solid ${T.line}`, boxSizing: "border-box" }, bar);
    const ic = ico(k, d, (kd - 32) / 2 - 1, (kd - 32) / 2 - 1, 32, T.ink);
    const ring = UI.el({ left: (x0 + x) + "px", top: (y0 + (h - kd) / 2) + "px", width: kd + "px", height: kd + "px", borderRadius: "50%", boxSizing: "border-box", border: `2px solid ${T.accent}`, opacity: 0 }, G);
    clicks.push([x + kd / 2, y0 + h / 2]);
    x += kd; parts.push(k);
    return { k, ic, ring };
  };
  const bell = hasBell ? round(BELL) : null, like = hasLike ? round(THUMB) : null;

  /* choreography */
  tl.fromTo(bar, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.6, ease: "expo.out", immediateRender: false }, t.inAt);
  tl.set(bar, { opacity: 0 }, 0);
  parts.forEach((p, i) => UI.enter(tl, p, t.inAt + 0.1 + i * 0.06, "rise", { d: 0.45, dy: 8 }));
  const keys = [null, bell, like].filter((k, i) => i === 0 || k);
  const cl = clicks.map((c) => [c[0] + x0, c[1]]);
  const bt = UI.beats(keys.length, Math.max(t.inAt + 0.8, t.imp + 0.2), t.exitAt - 1.1);
  for (let i = 1; i < bt.length; i++) bt[i] = Math.max(bt[i], bt[i - 1] + 0.4);
  const tip = (px, py) => [px - 7, py - 4];
  const path = [[...tip(cl[0][0] + 160, y0 + h + 90), bt[0] - 0.6], ...cl.map((c, i) => [...tip(c[0], c[1]), bt[i] - 0.06])];
  const cur = UI.cursor(tl, G, path, [], { size: 36 });
  cl.forEach((c, i) => {
    tl.to(cur, { scale: 0.86, duration: 0.07, ease: "power2.out" }, bt[i] - 0.07);
    tl.to(cur, { scale: 1, duration: 0.14, ease: "power2.out" }, bt[i]);
  });
  /* the cursor moves off and fades so the last key reads clean */
  tl.to(cur, { opacity: 0, x: "+=34", y: "+=26", duration: 0.35, ease: "power2.in" }, bt[bt.length - 1] + 0.22);
  /* subscribe: the key settles to the quiet done state */
  tl.to(sk, { background: T.raised, duration: 0.3, ease: "power2.out" }, bt[0]);
  tl.to(skA, { opacity: 0, y: -10, duration: 0.2, ease: "power2.in" }, bt[0]);
  tl.fromTo(skB, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.35, ease: "expo.out", immediateRender: false }, bt[0] + 0.12);
  [bell, like].filter(Boolean).forEach((o, i) => {
    const at = bt[i + 1];
    tl.to(o.ic.path, { attr: { fill: T.accent, stroke: T.accent }, duration: 0.25, ease: "power2.out" }, at);
    tl.fromTo(o.ring, { opacity: 0.9, scale: 1 }, { opacity: 0, scale: 1.4, duration: 0.6, ease: "expo.out", immediateRender: false }, at);
  });
  UI.leave(tl, bar);
};
