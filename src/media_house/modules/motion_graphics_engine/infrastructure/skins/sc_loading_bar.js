/* sc_loading_bar: a generic progress bar low in the frame that fills, stalls and jumps.
   Spec: {label, values?: [percent, ...], sub?, done?, beats?}
   values: the percentages reached, one per beat (default [100]); the bar holds (stalls) between
   beats with a quiet sheen running along the fill, a big step lands as a quick jump.  At 100 the
   optional `done` line replaces `sub` with a check.  Neutral UI, no brand. */
SKINS.sc_loading_bar = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const label = String(S.label == null ? "" : S.label).trim();
  const sub = S.sub != null ? String(S.sub).trim() : "";
  const done = S.done != null ? String(S.done).trim() : "";
  let vals = (Array.isArray(S.values) ? S.values : []).map(Number).filter((v) => isFinite(v)).map((v) => Math.min(100, Math.max(0, v)));
  if (!vals.length) vals = [100];
  const W = 1200, pad = 32, trackH = 14;
  const hasFoot = !!(sub || done);
  const H = pad + 34 + 18 + trackH + (hasFoot ? 18 + 30 : 0) + pad - 4;
  const R = UI.room(1690, 238, "center", "bottom"), G = R.g;
  const card = UI.panel(G, (1690 - W) / 2, 238 - H - 16, W, H, { r: T.r.lg });

  /* label (fitted) left, percent right */
  const pctW = 150, labW = W - pad * 2 - pctW - 16;
  const lSize = UI.fitSize(label.toUpperCase(), labW, 22, 15, UI.F.bold, 0.14);
  let lab = label.toUpperCase();
  while (lab.length > 1 && UI.measure(lab, lSize, UI.F.bold, 0.14) > labW) lab = lab.slice(0, -2) + "…";
  const labEl = UI.label(card, lab, pad, pad + 6, { size: lSize, color: T.ink2 });
  const pct = UI.text(card, "0 %", { left: (W - pad - pctW) + "px", width: pctW + "px", top: (pad - 6) + "px", textAlign: "right",
    fontSize: "40px", lineHeight: "44px", fontVariantNumeric: "tabular-nums" });
  const ty = pad + 34 + 18, tw = W - pad * 2;
  const track = UI.el({ left: pad + "px", top: ty + "px", width: tw + "px", height: trackH + "px", borderRadius: trackH / 2 + "px",
    background: T.line2, overflow: "hidden" }, card);
  const fill = UI.el({ left: "0px", top: "0px", width: tw + "px", height: trackH + "px", borderRadius: trackH / 2 + "px",
    background: T.accent, transformOrigin: "0 50%", transform: "scaleX(0)" }, track);
  const sheen = UI.el({ left: "-160px", top: "0px", width: "160px", height: trackH + "px",
    background: "linear-gradient(90deg, rgba(255,255,255,0), rgba(255,255,255,.55), rgba(255,255,255,0))", opacity: 0 }, track);
  let subEl = null, doneEl = null;
  const fy = ty + trackH + 18;
  const fitLine = (s, size, w) => { let x = s; while (x.length > 1 && UI.measure(x, size, UI.F.regular) > w) x = x.slice(0, -2) + "…"; return x; };
  if (sub) subEl = UI.text(card, fitLine(sub, 22, tw), { left: pad + "px", top: fy + "px", fontFamily: UI.F.regular, fontSize: "22px", color: T.ink3 });
  if (done) {
    doneEl = UI.el({ left: pad + "px", top: fy + "px", width: tw + "px", height: "30px", opacity: 0 }, card);
    UI.icon(doneEl, "check", 0, 2, 24, T.accent, 2.6);
    UI.text(doneEl, fitLine(done, 22, tw - 36), { left: "36px", top: "0px", fontFamily: UI.F.bold, fontSize: "22px", color: T.ink });
  }

  /* choreography: card rises; the bar moves to each value so it lands on that value's beat */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.55, dy: 14 });
  UI.enter(tl, labEl, t.inAt + 0.1, "mask", { d: 0.5 });
  const bt = UI.beats(vals.length, t.inAt + 0.7, t.exitAt - 0.6);
  const st = { v: 0 };
  const show = () => { pct.textContent = Math.round(st.v) + " %"; fill.style.transform = `scaleX(${st.v / 100})`; };
  let prev = 0, prevAt = t.inAt + 0.2;
  vals.forEach((v, i) => {
    const jump = Math.abs(v - prev) >= 30 && i > 0;
    const d = jump ? 0.28 : Math.max(0.25, Math.min(0.9, bt[i] - prevAt));
    const from = prev;
    tl.fromTo(st, { v: from }, { v, duration: d, ease: jump ? "expo.out" : "power2.inOut", immediateRender: false, onUpdate: show }, Math.max(prevAt, bt[i] - d));
    /* the stall: a sheen passes along the filled part while the bar waits for the next beat */
    const next = i + 1 < vals.length ? bt[i + 1] - 0.3 : t.exitAt;
    if (next - bt[i] > 0.7 && v > 0 && v < 100) {
      tl.set(sheen, { opacity: 1, x: 0 }, bt[i] + 0.1);
      tl.to(sheen, { x: tw * v / 100 + 160, duration: Math.min(1.1, next - bt[i] - 0.15), ease: "power1.inOut" }, bt[i] + 0.1);
      tl.set(sheen, { opacity: 0 }, Math.min(next, bt[i] + 1.25));
    }
    prev = v; prevAt = bt[i];
  });
  tl.set(st, { v: 0, onComplete: show }, 0);
  if (subEl) UI.enter(tl, subEl, t.inAt + 0.25, "rise", { d: 0.45, dy: 8 });
  const last = vals[vals.length - 1];
  if (doneEl && last >= 100) {
    if (subEl) tl.to(subEl, { opacity: 0, y: -8, duration: 0.22, ease: "power2.in" }, bt[bt.length - 1] + 0.05);
    UI.enter(tl, doneEl, bt[bt.length - 1] + 0.18, "rise", { d: 0.45, dy: 8 });
  } else if (doneEl) { tl.set(doneEl, { opacity: 0 }, 0); }
  UI.leave(tl, card);
};
