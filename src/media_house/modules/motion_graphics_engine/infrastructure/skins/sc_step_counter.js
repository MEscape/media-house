/* sc_step_counter: where the viewer is in a sequence (step n of N, item n of N).
   Spec: {index, total, label?, steps?: [..], beats?}
   index: the current step (1-based); total: how many; label: what is counted ("Schritt",
   "Batterie"); steps: optional names of the steps (shown under their segments when they fit).
   A slim glass strip low in the frame: the big step number rolls to the current one, a segmented
   progress bar fills the steps done (quiet) and lights the current one in the accent on the
   beat (spec.beats[0], else the impact). */
SKINS.sc_step_counter = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.32);
  const total = Math.max(1, Math.min(24, Math.round(Number(S.total) || 1)));
  const index = Math.max(1, Math.min(total, Math.round(Number(S.index) || 1)));
  const label = S.label != null ? String(S.label).trim() : "";
  const steps = Array.isArray(S.steps) ? S.steps.map((s) => (s == null ? "" : String(s).trim())) : [];
  const named = steps.some(Boolean);
  const W = 1690, H = 238, pad = 32, h = named ? 136 : 112;
  const R = UI.room(W, H, "left", "bottom"), G = R.g;
  const y0 = H - h - 8;
  const card = UI.panel(G, 0, y0, W, h, { r: T.r.lg, clip: true });
  /* left: label + number "02 / 05" */
  const digits = String(total).length < 2 ? 2 : String(total).length;
  const pad0 = (v) => String(Math.round(v)).padStart(digits, "0");
  const numSize = 60, numY = label ? 40 : (h - numSize * 1.1) / 2;
  let lab = null;
  if (label) lab = UI.label(card, label, pad, 18, { size: 17, color: T.ink2 });
  const num = UI.text(card, pad0(index > 1 ? index - 1 : index), { left: pad + "px", top: numY + "px", fontSize: numSize + "px", lineHeight: Math.round(numSize * 1.1) + "px", fontVariantNumeric: "tabular-nums", letterSpacing: "-0.01em" });
  const numW = UI.measure("0".repeat(digits), numSize, UI.F.bold) + 4;
  const of = UI.text(card, "/ " + pad0(total), { left: (pad + numW + 12) + "px", top: (numY + numSize * 0.42) + "px", fontSize: "28px", color: T.ink3, fontVariantNumeric: "tabular-nums" });
  const leftW = Math.max(pad + numW + 12 + UI.measure("/ " + pad0(total), 28, UI.F.bold), label ? pad + UI.measure(label.toUpperCase(), 17, UI.F.bold, 0.14) : 0) + 40;
  const divider = UI.el({ left: leftW + "px", top: "20px", width: "1px", height: (h - 40) + "px", background: T.line }, card);
  /* right: segments */
  const sx = leftW + 40, sw = W - sx - pad, gap = total > 12 ? 6 : 10, segW = (sw - gap * (total - 1)) / total;
  const segY = named ? 46 : (h - 8) / 2;
  const segs = [];
  for (let i = 0; i < total; i++) {
    const x = sx + i * (segW + gap);
    const track = UI.el({ left: x + "px", top: segY + "px", width: segW + "px", height: "8px", borderRadius: "4px", background: T.line2 }, card);
    const fill = UI.el({ left: "0px", top: "0px", width: segW + "px", height: "8px", borderRadius: "4px", transformOrigin: "0 50%",
      background: i + 1 === index ? T.accent : "rgba(255,255,255,.42)" }, track);
    let name = null;
    const s = steps[i] || "";
    if (named && s && segW >= 70) {
      const fs = 19;
      let txt = s;
      while (txt.length > 1 && UI.measure(txt + (txt === s ? "" : "…"), fs, UI.F.regular) > segW - 4) txt = txt.slice(0, -1).trimEnd();
      if (txt !== s) txt += "…";
      name = UI.text(card, txt, { left: x + "px", top: (segY + 24) + "px", fontSize: fs + "px", fontFamily: i + 1 === index ? UI.F.bold : UI.F.regular,
        color: i + 1 === index ? T.ink : i + 1 < index ? T.ink2 : T.ink3 });
    }
    segs.push({ track, fill, name, i });
  }

  /* choreography: strip opens, done segments fill quietly, the number rolls and the current lights */
  UI.enter(tl, card, t.inAt, "mask", { d: 0.6 });
  if (lab) UI.enter(tl, lab, t.inAt + 0.12, "mask", { d: 0.5 });
  tl.fromTo(divider, { scaleY: 0 }, { scaleY: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, t.inAt + 0.15);
  tl.set(divider, { scaleY: 0 }, 0);
  const lit = UI.beats(1, Math.max(t.inAt + 0.45, t.imp), t.exitAt - 0.6)[0];
  const doneD = Math.min(0.5, Math.max(0.2, lit - t.inAt - 0.3)), per = index > 1 ? doneD / (index - 1) : 0;
  segs.forEach((s) => {
    const cur = s.i + 1 === index, done = s.i + 1 < index;
    UI.enter(tl, s.track, t.inAt + 0.15 + s.i * Math.min(0.04, 0.4 / total), "rise", { d: 0.4, dy: 6 });
    if (s.name) UI.enter(tl, s.name, t.inAt + 0.2 + s.i * Math.min(0.04, 0.4 / total), "rise", { d: 0.4, dy: 6 });
    if (done || cur) {
      const at = cur ? lit : t.inAt + 0.25 + s.i * per;
      tl.fromTo(s.fill, { scaleX: 0 }, { scaleX: 1, duration: cur ? 0.6 : 0.3, ease: cur ? "expo.out" : "power2.out", immediateRender: false }, at);
      tl.set(s.fill, { scaleX: 0 }, 0);
    } else tl.set(s.fill, { scaleX: 0 }, 0);
  });
  UI.enter(tl, of, t.inAt + 0.15, "rise", { d: 0.45, dy: 8 });
  const st = { v: index - 1 };
  if (index > 1) {
    tl.fromTo(num, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.45, ease: "expo.out", immediateRender: false }, t.inAt + 0.1);
    tl.set(num, { opacity: 0 }, 0);
    tl.fromTo(st, { v: index - 1 }, { v: index, duration: 0.45, ease: "power2.inOut", immediateRender: false, onUpdate: () => { num.textContent = pad0(Math.round(st.v)); } }, lit - 0.2);
    tl.set(st, { v: index - 1, onComplete: () => { num.textContent = pad0(index - 1); } }, 0);
  } else UI.enter(tl, num, Math.min(lit - 0.2, t.inAt + 0.15), "maskUp", { d: 0.5 });
  UI.drift(tl, G, lit + 0.6, t.exitAt);
  tl.to(card, { opacity: 0, y: 10, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
