/* sc_waterfall: parts that add up to a total, full screen. Spec:
   {unit, steps: [{label, value}], total: {label, value?}, title?, eyebrow?, beats?}
   Each step is a floating glass bar that starts where the previous one ended (dashed connector),
   growing on its beat with its signed value; negative steps (savings) drop and read green.  The
   total bar rises from the baseline in the accent while its figure counts up.  The total is the
   sum of the steps unless `total.value` is given. */
SKINS.sc_waterfall = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const FT = (el, a, b, at) => { tl.fromTo(el, a, b, at); tl.set(el, a, 0); };
  const wrap = (s, size, fam, maxW) => {
    const words = String(s || "").split(/\s+/).filter(Boolean), lines = [];
    let cur = "";
    for (const w of words) { const nx = cur ? cur + " " + w : w; if (cur && UI.measure(nx, size, fam) > maxW) { lines.push(cur); cur = w; } else cur = nx; }
    if (cur) lines.push(cur);
    return lines;
  };
  const setType = (s, maxW, max, min, maxLines, fam) => {
    let size = max, lines = wrap(s, size, fam, maxW);
    while (size > min && (lines.length > maxLines || lines.some((l) => UI.measure(l, size, fam) > maxW))) { size -= 1; lines = wrap(s, size, fam, maxW); }
    return { size, lines };
  };

  const steps = (S.steps || []).map((s) => s && { label: String(s.label == null ? "" : s.label), p: UI.parse(s.value) }).filter((s) => s && s.p).slice(0, 8);
  const unit = S.unit != null ? String(S.unit) : (steps[0] && steps[0].p.suf) || "";
  const tp = S.total && S.total.value != null ? UI.parse(S.total.value) : null;
  const sum = steps.reduce((a, s) => a + s.p.num, 0);
  const total = tp ? tp.num : Math.round(sum * 100) / 100;
  const dec = Math.max(0, ...steps.map((s) => s.p.dec), tp ? tp.dec : 0);
  const grouped = Math.abs(total) >= 1000 || steps.some((s) => s.p.grouped);
  const money = unit === "€" || unit === "EUR";
  const fmtV = (v, sign) => (sign ? (v < 0 ? "− " : "+ ") : "") + UI.fmt(Math.abs(v), money ? Math.max(dec, 2) : dec, grouped) + (unit ? " " + unit : "");

  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 60%" }, root);

  /* header */
  const X = 136, W = 1920 - X * 2, head = [];
  let y = 88;
  if (S.eyebrow) { head.push(UI.label(cam, S.eyebrow, X, y, { size: 22, color: T.accent })); y += 40; }
  if (S.title) { const ts = UI.fitSize(String(S.title), W, 56, 32, UI.F.bold); head.push(UI.text(cam, S.title, { left: X + "px", top: y + "px", fontSize: ts + "px" })); y += ts * 1.2; }

  /* geometry */
  const n = steps.length, slots = n + 1, slot = W / slots;
  const bw = Math.min(230, slot * 0.58);
  const base = 1080 - 230, topY = Math.max(250, y + 130);
  let run = 0; const levels = steps.map((s) => { const a = run; run += s.p.num; return [a, run]; });
  const hi = Math.max(total, 0, ...levels.map((l) => Math.max(l[0], l[1]))), lo = Math.min(0, ...levels.map((l) => Math.min(l[0], l[1])));
  const k = (base - topY) / ((hi - lo) || 1);
  const Y = (v) => base - (v - lo) * k;
  /* faint grid */
  const grid = [0.25, 0.5, 0.75, 1].map((f) => UI.hairline(cam, X, Y(lo + (hi - lo) * f), W, { color: "rgba(255,255,255,.05)" }));
  const baseL = UI.hairline(cam, X, Y(0), W, { color: "rgba(255,255,255,.35)" });

  const valSz = Math.min(40, UI.fitSize(fmtV(-Math.max(...steps.map((s) => Math.abs(s.p.num)), 0), true), slot - 16, 40, 18, UI.F.bold));
  const labSz0 = Math.min(26, Math.max(18, Math.round(slot / 11)));
  const bars = steps.map((s, i) => {
    const cx = X + slot * (i + 0.5), [a, b] = levels[i], neg = s.p.num < 0;
    const y0 = Math.min(Y(a), Y(b)), h = Math.max(4, Math.abs(Y(a) - Y(b)));
    const bar = UI.el({ left: (cx - bw / 2) + "px", top: y0 + "px", width: bw + "px", height: h + "px", borderRadius: "8px", boxSizing: "border-box",
      background: neg ? "linear-gradient(180deg, rgba(61,220,132,.30), rgba(61,220,132,.14))" : "linear-gradient(180deg, rgba(255,255,255,.26), rgba(255,255,255,.10))",
      border: `1px solid ${neg ? "rgba(61,220,132,.55)" : "rgba(255,255,255,.28)"}`, boxShadow: "0 18px 40px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.25)",
      transformOrigin: neg ? "50% 0" : "50% 100%" }, cam);
    const vt = UI.text(cam, fmtV(s.p.num, i > 0), { left: (cx - slot / 2) + "px", width: slot + "px", textAlign: "center", top: (y0 - valSz * 1.3 - 10) + "px",
      fontSize: valSz + "px", fontVariantNumeric: "tabular-nums", color: neg ? T.good : T.ink });
    const ty = setType(s.label, slot - 24, labSz0, 15, 2, UI.F.regular);
    const lab = UI.el({ left: (cx - slot / 2) + "px", top: (base + 26) + "px", width: slot + "px", height: "80px" }, cam);
    ty.lines.forEach((l, j) => UI.text(lab, l, { left: "0px", top: (j * ty.size * 1.3) + "px", width: slot + "px", textAlign: "center", fontSize: ty.size + "px",
      fontFamily: UI.F.regular, color: T.ink2 }));
    let con = null;
    if (i < n) {                                   // connector to the next bar (or the total)
      const x0 = cx + bw / 2, x1 = X + slot * (i + 1.5) - bw / 2;
      con = UI.el({ left: x0 + "px", top: (Y(b) - 1) + "px", width: (x1 - x0) + "px", height: "2px", transformOrigin: "0 50%",
        backgroundImage: "linear-gradient(90deg, rgba(255,255,255,.45) 50%, transparent 50%)", backgroundSize: "10px 2px" }, cam);
    }
    return { bar, vt, lab, con };
  });
  /* total */
  const tcx = X + slot * (n + 0.5), ty0 = Y(Math.max(total, 0)), th = Math.max(4, Math.abs(Y(total) - Y(0)));
  const tBar = UI.el({ left: (tcx - bw / 2) + "px", top: Math.min(ty0, Y(0)) + "px", width: bw + "px", height: th + "px", borderRadius: "8px",
    background: `linear-gradient(180deg, ${T.accent}, ${T.accent}D0)`, boxShadow: `0 24px 60px ${T.accent}30, 0 18px 40px rgba(0,0,0,.4), inset 0 1px 0 rgba(255,255,255,.5)`,
    transformOrigin: "50% 100%" }, cam);
  const tSz = UI.fitSize(fmtV(total), Math.min(slot - 12, 460), 64, 22, UI.F.bold);
  const tVal = UI.text(cam, "", { left: (tcx - 260) + "px", width: "520px", textAlign: "center", top: (ty0 - tSz * 1.25 - 12) + "px", fontSize: tSz + "px",
    fontVariantNumeric: "tabular-nums", color: T.accent, letterSpacing: "-0.01em" });
  const tl2 = setType(String((S.total && S.total.label) || "").toUpperCase(), slot - 16, 24, 14, 2, UI.F.bold);
  const tLab = UI.el({ left: (tcx - slot / 2) + "px", top: (base + 26) + "px", width: slot + "px", height: "80px" }, cam);
  tl2.lines.forEach((l, j) => UI.text(tLab, l, { left: "0px", top: (j * tl2.size * 1.35) + "px", width: slot + "px", textAlign: "center", fontSize: tl2.size + "px",
    letterSpacing: "0.1em", color: T.ink }));

  /* ---------- choreography ---------- */
  FT(cam, { scale: 1 }, { scale: 1.04, duration: t.exitAt + t.ex - t.inAt, ease: "sine.inOut", immediateRender: false }, t.inAt);
  head.forEach((h, i) => UI.enter(tl, h, t.inAt + 0.05 + i * 0.07, "rise", { d: 0.6, dy: 12 }));
  grid.concat([baseL]).forEach((g, i) => FT(g, { scaleX: 0 }, { scaleX: 1, duration: 1.0, ease: "expo.out", immediateRender: false }, t.inAt + 0.1 + i * 0.04));
  const first = Math.max(t.imp - 0.1, t.inAt + 0.4);
  const bt = UI.beats(n + 1, first, Math.max(first, t.exitAt - 1.4));
  bars.forEach((B, i) => {
    const b = bt[i];
    UI.enter(tl, B.lab, b - 0.05, "rise", { d: 0.5, dy: 8 });
    FT(B.bar, { scaleY: 0, opacity: 1 }, { scaleY: 1, duration: 0.65, ease: "expo.out", immediateRender: false }, b);
    tl.set(B.bar, { opacity: 0 }, 0); tl.set(B.bar, { opacity: 1 }, b);
    UI.enter(tl, B.vt, b + 0.25, "rise", { d: 0.5, dy: 10 });
    if (B.con) FT(B.con, { scaleX: 0 }, { scaleX: 1, duration: 0.45, ease: "power3.out", immediateRender: false }, b + 0.45);
  });
  const tb = bt[n];
  UI.enter(tl, tLab, tb - 0.05, "rise", { d: 0.5, dy: 8 });
  FT(tBar, { scaleY: 0 }, { scaleY: 1, duration: 0.9, ease: "expo.out", immediateRender: false }, tb);
  UI.enter(tl, tVal, tb + 0.05, "rise", { d: 0.4, dy: 10 });
  UI.roll(tl, tVal, 0, total, tb + 0.05, 0.9, { dec: money ? Math.max(dec, 2) : dec, grouped, suf: unit ? " " + unit : "" });
  tl.set(tVal, { opacity: 0 }, 0);
  /* hold: the step bars step back a touch so the total carries the frame */
  bars.forEach((B) => tl.to([B.bar, B.vt], { opacity: 0.6, duration: 0.6, ease: "power2.inOut" }, tb + 0.9));
  tl.to(cam, { opacity: 0, y: -12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
