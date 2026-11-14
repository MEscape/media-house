/* sc_rank: a chapter card "BATTERIE 2/5". Spec:
   {index, total, name, chip?, price?, label?, beats?}
   `label` (optional) is the chapter word set in small caps ("Batterie"); `index` is 1-based.
   The large index rolls up from the previous one, a step strip shows where we are (done steps
   dim, the current step in the accent), and the name is set large and lands on the impact. */
SKINS.sc_rank = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  /* local helper: s wrapped into at most two measured lines (breaks at spaces and after hyphens),
     the last line ellipsized; set with white-space: pre so nothing of a third line can show */
  const wrap2 = (s, size, fam, w) => {
    const toks = [], re = /(\s*)([^\s-]+-?|-)/g; let m;
    while ((m = re.exec(String(s)))) toks.push([m[1] ? " " : "", m[2]]);
    const L = [""];
    toks.forEach(([sp, tk]) => {
      const k = L.length - 1, t = L[k] ? L[k] + sp + tk : tk;
      if (!L[k] || UI.measure(t, size, fam) <= w) L[k] = t; else L.push(tk);
    });
    const out = L.slice(0, 2);
    if (L.length > 2) out[1] += " " + L.slice(2).join(" ");
    return out.map((ln) => { if (UI.measure(ln, size, fam) <= w) return ln; let x = ln; while (x.length > 1 && UI.measure(x + "…", size, fam) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; }).join("\n");
  };
  const has = (v) => v != null && String(v).trim() !== "";
  const total = Math.max(1, Math.round(Number(S.total) || 1));
  const index = Math.min(total, Math.max(1, Math.round(Number(S.index) || 1)));
  const name = String(S.name || "");
  const W = 560, pad = 32, inner = W - pad * 2;

  const topRow = has(S.label) || has(S.chip) ? 48 : 0;
  const numSize = 152, numLH = Math.round(numSize * 0.98);
  const numY = 20 + topRow;
  const stripY = numY + numLH + 16;
  let nSize = UI.fitSize(name, inner, 60, 36, UI.F.bold), nLines = 1;
  if (UI.measure(name, nSize, UI.F.bold) > inner) { nSize = 40; nLines = 2; }
  const nameY = stripY + 8 + 32, nameH = Math.round(nSize * 1.1) * nLines;
  const priceTxt = has(S.price) ? (UI.parse(S.price) ? UI.money(UI.parse(S.price).num) : String(S.price)) : "";
  const H = nameY + nameH + (priceTxt ? 12 + 40 : 0) + 32;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H, { clip: true });

  let chip = null, chipW = 0;
  if (has(S.chip)) { chip = UI.chip(card, S.chip, 0, 24, { size: 16 }); chipW = chip._w; chip.style.left = (W - pad - chipW) + "px"; }
  let lab = null;
  if (has(S.label)) {
    const lt = String(S.label).toUpperCase(), ls = UI.fitSize(lt, inner - chipW - 16, 20, 14, UI.F.bold, 0.14);
    lab = UI.label(card, lt, pad, 30 + (20 - ls) * 0.5, { size: ls, color: T.ink2, w: inner - chipW - 16 });
    Object.assign(lab.style, { overflow: "hidden", textOverflow: "ellipsis" });
  }

  /* depth: the index set huge and faint behind everything, drifting slower than the card */
  const bigSize = Math.min(440, Math.round(H * 1.15)), bigTxt = String(index).padStart(2, "0");
  const bigW = UI.measure(bigTxt, bigSize, UI.F.bold);
  const big = UI.text(card, bigTxt, { left: (P.side === "left" ? W - bigW * 0.86 : W - bigW * 0.86) + "px", top: (H - bigSize * 0.98) + "px", fontSize: bigSize + "px",
    lineHeight: bigSize + "px", letterSpacing: "-0.04em", color: "rgba(255,255,255,.035)", fontVariantNumeric: "tabular-nums" });

  /* the index: a column that rolls from the previous number to this one inside a mask */
  const prevTxt = index > 1 ? String(index - 1) : "";
  const curTxt = String(index);
  const numW = Math.max(UI.measure(curTxt, numSize, UI.F.bold), UI.measure(prevTxt, numSize, UI.F.bold));
  const mask = UI.el({ left: (pad - 6) + "px", top: numY + "px", width: (numW + 16) + "px", height: numLH + "px", overflow: "hidden" }, card);
  const col = UI.el({ left: "0px", top: "0px", width: (numW + 16) + "px", height: (numLH * 2) + "px" }, mask);
  const numCss = { left: "6px", fontSize: numSize + "px", lineHeight: numLH + "px", letterSpacing: "-0.03em", fontVariantNumeric: "tabular-nums" };
  UI.text(col, prevTxt, Object.assign({ top: "0px", color: T.ink3 }, numCss));
  UI.text(col, curTxt, Object.assign({ top: numLH + "px", color: T.ink }, numCss));
  const ofTxt = "/ " + total;
  const of = UI.text(card, ofTxt, { left: (pad + numW + 14) + "px", top: (numY + 87) + "px", fontSize: "44px", color: T.ink3, fontVariantNumeric: "tabular-nums" });

  /* step strip */
  const gap = total > 12 ? 4 : 8, segW = Math.max(2, (inner - gap * (total - 1)) / total);
  const segs = [];
  for (let k = 0; k < total; k++) {
    const done = k < index - 1, isCur = k === index - 1;
    const s = UI.el({ left: (pad + k * (segW + gap)) + "px", top: stripY + "px", width: segW + "px", height: "8px", borderRadius: "4px",
      background: done ? "rgba(255,255,255,.46)" : "rgba(255,255,255,.12)", overflow: "hidden" }, card);
    const fill = isCur ? UI.el({ left: "0px", top: "0px", width: segW + "px", height: "8px", background: T.accent, transformOrigin: "0 50%" }, s) : null;
    segs.push({ s, fill });
  }

  const nameEl = UI.text(card, nLines > 1 ? wrap2(name, nSize, UI.F.bold, inner) : name, { left: pad + "px", top: nameY + "px", fontSize: nSize + "px", lineHeight: Math.round(nSize * 1.1) + "px", letterSpacing: "-0.01em",
    width: inner + "px", height: nameH + "px", whiteSpace: nLines > 1 ? "pre" : "nowrap" });
  const priceEl = priceTxt ? UI.text(card, priceTxt, { left: pad + "px", top: (nameY + nameH + 12) + "px", fontSize: "32px", color: T.ink2, fontVariantNumeric: "tabular-nums" }) : null;

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  if (lab) UI.enter(tl, lab, t.inAt + 0.1, "mask", { d: 0.5 });
  if (chip) UI.enter(tl, chip, t.inAt + 0.16, "scale", { d: 0.45, from: 0.9 });
  UI.enter(tl, mask, t.inAt + 0.1, "rise", { d: 0.5, dy: 12 });
  UI.enter(tl, of, t.inAt + 0.2, "rise", { d: 0.5, dy: 10 });
  segs.forEach((sg, k) => UI.enter(tl, sg.s, t.inAt + 0.15 + k * Math.min(0.05, 0.4 / total), "rise", { d: 0.4, dy: 6 }));
  const rollAt = Math.max(t.inAt + 0.2, t.imp - 0.5);
  tl.set(col, { y: prevTxt ? 0 : -numLH }, 0);
  if (prevTxt) tl.to(col, { y: -numLH, duration: 0.5, ease: "expo.inOut" }, rollAt);
  UI.enter(tl, big, t.inAt + 0.1, "rise", { d: 0.9, dy: 24 });
  tl.to(big, { x: P.side === "left" ? 14 : -14, duration: Math.max(0.5, t.exitAt - t.inAt - 0.4), ease: "sine.inOut" }, t.inAt + 0.4);
  const cs = segs[index - 1].fill;
  tl.set(cs, { scaleX: 0 }, 0);
  tl.fromTo(cs, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, rollAt + 0.2);
  UI.enter(tl, nameEl, Math.max(t.inAt + 0.2, t.imp - 0.4), "maskUp", { d: 0.6 });
  if (priceEl) UI.enter(tl, priceEl, t.imp + 0.05, "rise", { d: 0.5, dy: 8 });
  UI.drift(tl, G, t.imp + 0.6, t.exitAt);
  UI.leave(tl, card);
};
