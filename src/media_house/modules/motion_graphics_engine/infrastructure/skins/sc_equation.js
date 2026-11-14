/* sc_equation: a computation walked through like a written sum. Spec:
   {terms: [{value, label}], ops?: ["÷", ...], result: {value, label}, approx?, title?, beats?}
   One row per term (operator column, label, value right-aligned with its unit set smaller), a rule,
   then the result in a raised row in the accent ("≈" when approx, else "=").  ops[i] sits between
   term i and i+1 (the last op repeats when ops is short).  Each term lands on its beat, the result
   counts up on the last beat (beats: n terms + 1; without beats a calm stagger, result at the impact). */
SKINS.sc_equation = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const terms = (S.terms || []).filter((x) => x && has(x.value));
  const res = S.result && has(S.result.value) ? S.result : null;
  if (!terms.length && !res) return;
  const ops = (S.ops || []).map(String);
  const opOf = (i) => (ops.length ? ops[Math.min(i, ops.length - 1)] : "×");
  /* a value as {num text, unit}: numbers German-formatted, strings parsed ("1.183 g" -> "1.183" + "g") */
  const split = (v) => {
    if (typeof v === "number") return { n: UI.fmt(v, Number.isInteger(v) ? 0 : (String(v).split(".")[1] || "").length, Math.abs(v) >= 1000), u: "", p: UI.parse(v) };
    const p = K.parseNumber(String(v));
    if (!p) return { n: String(v), u: "", p: null };
    const inline = /^(€|\$|%|EUR)$/i.test(String(p.suf || "").trim());      // currency / percent stay full size
    return { n: p.pre + UI.fmt(p.num, p.dec, p.grouped) + (inline ? " " + p.suf : ""), u: inline ? "" : (p.suf || ""), p, inline };
  };
  const n = terms.length;
  const W = 560, pad = 32, inner = W - pad * 2, opW = 48;
  const rowH = n <= 3 ? 72 : n <= 5 ? 60 : 52, vs = n <= 3 ? 44 : n <= 5 ? 38 : 32;
  const head = has(S.title) ? 64 : 0;
  const top = 24 + head, resH = 112;
  const H = top + n * rowH + (res ? 20 + resH : 0) + 24;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  let titleEl = null;
  if (head) {
    const tt = String(S.title).toUpperCase(), ts = UI.fitSize(tt, inner, 20, 14, UI.F.bold, 0.14);
    titleEl = UI.label(card, tt, pad, 32, { size: ts, color: T.ink2, w: inner });
    Object.assign(titleEl.style, { overflow: "hidden", textOverflow: "ellipsis" });
  }

  /* value block right-aligned at xr, vertically centred on cy */
  function valueBlock(parent, v, xr, cy, size, color) {
    const sp = split(v), uSize = Math.round(size * 0.5);
    const uW = sp.u ? UI.measure(sp.u, uSize, UI.F.bold) + size * 0.16 : 0;
    const nW = UI.measure(sp.n, size, UI.F.bold);
    const g = UI.el({ left: (xr - nW - uW) + "px", top: (cy - size * 0.6) + "px", width: (nW + uW + 2) + "px", height: (size * 1.2) + "px" }, parent);
    const num = UI.text(g, sp.n, { left: "0px", top: "0px", fontSize: size + "px", lineHeight: (size * 1.2) + "px", color, fontVariantNumeric: "tabular-nums", letterSpacing: "-0.01em" });
    const unit = sp.u ? UI.text(g, sp.u, { left: (nW + size * 0.16) + "px", top: (size * 0.95 - uSize * 0.925) + "px", fontSize: uSize + "px", color: T.ink2 }) : null;
    return { g, num, unit, w: nW + uW, sp };
  }

  const rows = terms.map((tm, i) => {
    const g = UI.el({ left: "0px", top: (top + i * rowH) + "px", width: W + "px", height: rowH + "px" }, card);
    const op = i ? UI.text(g, opOf(i - 1), { left: pad + "px", width: "32px", textAlign: "center", top: (rowH / 2 - 22) + "px", fontSize: "34px", lineHeight: "40px", color: T.ink3 }) : null;
    let size = vs, vb = valueBlock(g, tm.value, W - pad, rowH / 2, size, T.ink);
    const maxV = inner - opW - 120;
    if (vb.w > maxV) { g.removeChild(vb.g); size = Math.max(20, Math.floor(vs * maxV / vb.w)); vb = valueBlock(g, tm.value, W - pad, rowH / 2, size, T.ink); }
    const lW = inner - opW - vb.w - 20, lab = String(tm.label || "");
    const ls = UI.fitSize(lab, lW, 22, 15, UI.F.regular);
    const label = UI.text(g, lab, { left: (pad + opW) + "px", top: (rowH / 2 - ls * 0.62) + "px", fontSize: ls + "px", fontFamily: UI.F.regular, color: T.ink2,
      width: lW + "px", overflow: "hidden", textOverflow: "ellipsis" });
    const line = i < n - 1 ? UI.hairline(g, pad + opW, rowH - 1, inner - opW, { color: T.line2 }) : null;
    return { g, op, vb, label, line };
  });

  let rule = null, rBox = null, rOp = null, rVal = null, rLab = null;
  if (res) {
    const ry = top + n * rowH + 12;
    rule = UI.el({ left: pad + "px", top: ry + "px", width: inner + "px", height: "2px", background: "rgba(255,255,255,.6)", transformOrigin: "100% 50%" }, card);
    rBox = UI.el({ left: (pad - 12) + "px", top: (ry + 16) + "px", width: (inner + 24) + "px", height: (resH - 8) + "px", borderRadius: T.r.lg + "px", background: T.raised,
      border: `1px solid ${T.line2}`, boxSizing: "border-box" }, card);
    const cy = (resH - 8) / 2, bw = inner + 24;
    rOp = UI.text(rBox, S.approx ? "≈" : "=", { left: "12px", width: "32px", textAlign: "center", top: (cy - 26) + "px", fontSize: "44px", lineHeight: "52px", color: T.accent });
    let size = 64; rVal = valueBlock(rBox, res.value, bw - 12, cy, size, T.accent);
    const maxV = bw - 12 - 60 - 156;
    if (rVal.w > maxV) { rBox.removeChild(rVal.g); size = Math.max(28, Math.floor(64 * maxV / rVal.w)); rVal = valueBlock(rBox, res.value, bw - 12, cy, size, T.accent); }
    const lW = bw - 12 - 60 - rVal.w - 16, lab = String(res.label || "");
    const ls = UI.fitSize(lab, lW, 22, 15, UI.F.bold);
    rLab = UI.text(rBox, lab, { left: "60px", top: (cy - ls * 0.62) + "px", fontSize: ls + "px", color: T.ink, width: lW + "px", overflow: "hidden", textOverflow: "ellipsis" });
  }

  /* choreography: terms on their beats, then the rule draws and the result counts up */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  if (titleEl) UI.enter(tl, titleEl, t.inAt + 0.1, "mask", { d: 0.5 });
  const hasBeats = (S.beats || []).length > 0;
  const k = n + (res ? 1 : 0);
  let starts;
  if (hasBeats) starts = UI.beats(k, t.inAt + 0.2, t.exitAt - 1.0);
  else {
    const resAt = Math.min(t.exitAt - 1.0, Math.max(t.imp, t.inAt + 0.25 + 0.32 * n));
    starts = []; for (let i = 0; i < n; i++) starts.push(Math.min(resAt - 0.3, t.inAt + 0.2 + 0.32 * i));
    if (res) starts.push(resAt);
  }
  /* skeleton (operators, labels) builds with the card; each value lands on its beat */
  rows.forEach((r, i) => {
    const sk = t.inAt + 0.2 + i * 0.06, at = Math.max(starts[i], sk + 0.1);
    if (r.op) UI.enter(tl, r.op, sk, "scale", { d: 0.45, from: 0.7 });
    UI.enter(tl, r.label, sk + 0.03, "rise", { d: 0.45, dy: 8 });
    tl.set(r.label, { color: T.ink3 }, 0);
    tl.to(r.label, { color: T.ink2, duration: 0.3, ease: "power2.out" }, at);
    UI.enter(tl, r.vb.g, at, "maskUp", { d: 0.55 });
    if (r.line) { tl.set(r.line, { scaleX: 0 }, 0); tl.fromTo(r.line, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, sk + 0.06); }
  });
  if (res) {
    const at = starts[n];
    tl.set(rule, { scaleX: 0 }, 0);
    tl.fromTo(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, at - 0.3);
    UI.enter(tl, rBox, at - 0.2, "rise", { d: 0.5, dy: 10 });
    UI.enter(tl, rOp, at - 0.1, "scale", { d: 0.45, from: 0.7 });
    UI.enter(tl, rLab, at - 0.05, "rise", { d: 0.45, dy: 8 });
    const p = rVal.sp.p;
    if (p && p.num > 0) {
      const dec = p.dec || 0, tail = rVal.sp.inline ? " " + p.suf : "", show = (v) => (p.pre || "") + UI.fmt(v, dec, p.grouped) + tail;
      rVal.num.textContent = show(0);
      const st = { v: 0 };
      tl.fromTo(st, { v: 0 }, { v: p.num, duration: 0.7, ease: "expo.out", immediateRender: false, onUpdate: () => { rVal.num.textContent = show(st.v); } }, at - 0.1);
    }
    UI.enter(tl, rVal.g, at - 0.1, "rise", { d: 0.5, dy: 10 });
    /* focus moves to the result: the terms settle back */
    rows.forEach((r) => tl.to(r.vb.num, { color: T.ink2, duration: 0.4, ease: "power2.out" }, at + 0.2));
  }
  UI.drift(tl, G, starts[k - 1] + 0.4, t.exitAt);
  UI.leave(tl, card);
};
