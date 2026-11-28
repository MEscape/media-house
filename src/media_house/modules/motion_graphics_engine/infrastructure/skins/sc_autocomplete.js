/* sc_autocomplete: a generic search field whose suggestions drop below while the query is typed
   (invented neutral light UI, no brand).  Spec: {query, suggestions: [..], pick?, beats?: [type, pick]}
   The query types with a caret; the dropdown opens a third of the way in (typed part light, the
   completion bold); on the pick beat the selection steps down to `pick` (0-based, default the first
   suggestion that starts with the query) and the field takes the picked text.  Up to 6 rows. */
SKINS.sc_autocomplete = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.3);
  const query = String(S.query == null ? "" : S.query).trim();
  const sugg = (Array.isArray(S.suggestions) ? S.suggestions : []).map((s) => String(s == null ? "" : s).trim()).filter(Boolean).slice(0, 6);
  if (!sugg.length) sugg.push(query);
  const low = (s) => s.toLocaleLowerCase("de");
  let pick = Number.isInteger(S.pick) && S.pick >= 0 && S.pick < sugg.length ? S.pick : sugg.findIndex((s) => low(s).startsWith(low(query)));
  if (pick < 0) pick = 0;
  const prefixLen = (a, b) => { let i = 0; while (i < a.length && i < b.length && low(a[i]) === low(b[i])) i++; return i; };
  const fit1 = (s, size, fam, w) => { let x = String(s); while (x.length > 1 && UI.measure(x, size, fam) > w) x = x.slice(0, -2) + "…"; return x; };

  const W = 580, FH = 76, rowH = 62, ddPad = 8, gap = 10;
  const ddH = ddPad * 2 + sugg.length * rowH, H = FH + gap + ddH;
  const R = UI.room(W, H), G = R.g;
  const field = UI.el({ left: "0px", top: "0px", width: W + "px", height: FH + "px", borderRadius: FH / 2 + "px", background: L.card,
    boxShadow: "0 18px 44px rgba(0,0,0,.38), 0 2px 6px rgba(0,0,0,.22)" }, G);
  const ring = UI.el({ left: "-5px", top: "-5px", width: (W + 10) + "px", height: (FH + 10) + "px", borderRadius: (FH / 2 + 5) + "px", boxSizing: "border-box",
    border: "2px solid rgba(47,107,255,.62)", boxShadow: "0 0 0 6px rgba(47,107,255,.16)", opacity: 0 }, G);
  UI.icon(field, "search", 26, (FH - 28) / 2, 28, L.ink3, 2.2);
  const tx = 70, tw = W - tx - 36;
  const qSize = Math.min(UI.fitSize(query, tw, 28, 20, UI.F.regular), UI.fitSize(sugg[pick], tw, 28, 20, UI.F.regular));
  const qShown = fit1(query, qSize, UI.F.regular, tw);
  const line = UI.el({ left: tx + "px", top: "0px", width: tw + "px", height: FH + "px", display: "flex", alignItems: "center", whiteSpace: "pre",
    fontFamily: UI.F.regular, fontSize: qSize + "px", color: L.ink }, field);
  const typed = document.createElement("span"); line.appendChild(typed);
  const car = document.createElement("span"); line.appendChild(car);
  Object.assign(car.style, { display: "inline-block", width: "3px", height: Math.round(qSize * 1.15) + "px", marginLeft: "2px", flex: "none", background: L.focus, borderRadius: "2px" });
  const swap = UI.text(field, fit1(sugg[pick], qSize, UI.F.regular, tw), { left: tx + "px", top: "0px", lineHeight: FH + "px", fontFamily: UI.F.regular,
    fontSize: qSize + "px", color: L.ink, opacity: 0 });

  const dd = UI.el({ left: "0px", top: (FH + gap) + "px", width: W + "px", height: ddH + "px", borderRadius: T.r.xl + "px", background: L.card,
    boxShadow: "0 24px 60px rgba(0,0,0,.36), 0 2px 6px rgba(0,0,0,.2)", overflow: "hidden", transformOrigin: "50% 0" }, G);
  const sel = UI.el({ left: "8px", top: (ddPad + 2) + "px", width: (W - 16) + "px", height: (rowH - 4) + "px", borderRadius: T.r.md + "px", background: L.bg, opacity: 0 }, dd);
  const selBar = UI.el({ left: "0px", top: "12px", width: "4px", height: (rowH - 28) + "px", borderRadius: "2px", background: L.focus }, sel);
  const rows = sugg.map((s, i) => {
    const r = UI.el({ left: "0px", top: (ddPad + i * rowH) + "px", width: W + "px", height: rowH + "px" }, dd);
    UI.icon(r, "search", 28, (rowH - 22) / 2, 22, L.ink3, 2);
    const rs = UI.fitSize(s, W - 110, 24, 18, UI.F.bold), shown = fit1(s, rs, UI.F.bold, W - 110);
    const k = Math.min(prefixLen(s, query), shown.length);
    const box = UI.el({ left: "70px", top: "0px", width: (W - 100) + "px", height: rowH + "px", lineHeight: rowH + "px", whiteSpace: "nowrap", fontSize: rs + "px", color: L.ink }, r);
    const a = document.createElement("span"); a.textContent = shown.slice(0, k); a.style.fontFamily = UI.F.regular; a.style.color = L.ink2;
    const b = document.createElement("span"); b.textContent = shown.slice(k); b.style.fontFamily = UI.F.bold;
    box.appendChild(a); box.appendChild(b);
    return r;
  });

  /* timing: type, then pick */
  const bs = (S.beats || []).map(Number).filter(isFinite);
  const nCh = Array.from(qShown).length;
  let b0 = bs[0] != null ? Math.max(bs[0], t.inAt + 0.35) : t.inAt + 0.4;
  let te = b0 + Math.min(1.5, Math.max(0.5, nCh * 0.055));
  let b1 = bs[1] != null ? Math.max(bs[1], te + 0.4) : Math.max(te + 0.5, t.imp + 0.3);
  const stepD = 0.14, need = b1 + pick * stepD + 0.9;
  if (need > t.exitAt) { const k = Math.max(0.4, (t.exitAt - 0.9 - pick * stepD - t.inAt) / (b1 - t.inAt)); b0 = t.inAt + (b0 - t.inAt) * k; te = t.inAt + (te - t.inAt) * k; b1 = t.inAt + (b1 - t.inAt) * k; }

  /* choreography */
  UI.enter(tl, field, t.inAt, "rise", { d: 0.55, dy: 14 });
  tl.fromTo(ring, { opacity: 0, scale: 1.02 }, { opacity: 1, scale: 1, duration: 0.35, ease: "power3.out", immediateRender: false }, b0 - 0.25);
  tl.set(ring, { opacity: 0 }, 0);
  const chars = Array.from(qShown), st = { k: 0 };
  const show = () => { typed.textContent = chars.slice(0, Math.floor(st.k + 0.0001)).join(""); };
  typed.textContent = "";
  tl.fromTo(st, { k: 0 }, { k: chars.length, duration: te - b0, ease: "none", immediateRender: false, onUpdate: show }, b0);
  tl.set(st, { k: 0, onComplete: show }, 0);
  for (let x = t.inAt, i = 0; x < b1; x += 0.5, i++) tl.set(car, { opacity: (x < b0 || x > te) ? (i % 2 ? 0 : 1) : 1 }, x);
  tl.set(car, { opacity: 0 }, 0); tl.set(car, { opacity: 0 }, b1 + stepD * pick + 0.1);
  const ddAt = b0 + (te - b0) * 0.33;
  tl.fromTo(dd, { opacity: 0, scaleY: 0.92, y: -8 }, { opacity: 1, scaleY: 1, y: 0, duration: 0.4, ease: "expo.out", immediateRender: false }, ddAt);
  tl.set(dd, { opacity: 0 }, 0);
  rows.forEach((r, i) => UI.enter(tl, r, ddAt + 0.05 + i * 0.06, "rise", { d: 0.35, dy: 6 }));
  /* keyboard selection: steps row by row to the pick, then the field takes it */
  tl.fromTo(sel, { opacity: 0 }, { opacity: 1, duration: 0.15, immediateRender: false }, b1);
  tl.set(sel, { opacity: 0, y: 0 }, 0);
  for (let i = 1; i <= pick; i++) tl.to(sel, { y: i * rowH, duration: stepD * 0.9, ease: "power2.out" }, b1 + i * stepD);
  const enterAt = b1 + pick * stepD + 0.25;
  tl.fromTo(selBar, { scaleY: 1 }, { scaleY: 1.2, duration: 0.08, yoyo: true, repeat: 1, immediateRender: false }, enterAt - 0.08);
  if (sugg[pick] !== query) { tl.set(line, { opacity: 0 }, enterAt); tl.set(swap, { opacity: 1 }, enterAt); tl.set(line, { opacity: 1 }, 0); tl.set(swap, { opacity: 0 }, 0); }
  rows.forEach((r, i) => { if (i !== pick) tl.to(r, { opacity: 0.45, duration: 0.3, ease: "power2.out" }, enterAt + 0.05); });
  UI.drift(tl, G, enterAt + 0.2, t.exitAt);
  [field, dd, ring].forEach((e) => tl.to(e, { opacity: 0, y: -10, duration: t.ex, ease: "power2.in" }, t.exitAt));
};
