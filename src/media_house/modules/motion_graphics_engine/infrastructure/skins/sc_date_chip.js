/* sc_date_chip: a dated moment (deadline, start). Spec: {label, date, beats?}
   A calendar leaf (month band in the accent, the day set large) flips down onto the page; beside
   it the label as an eyebrow and the date written out ("22. November").  A date that does not
   parse as d.m.(y) is set as given and the leaf shows a calendar glyph. */
SKINS.sc_date_chip = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.32);
  const MON = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
  const raw = String(S.date == null ? "" : S.date).trim();
  const label = S.label != null ? String(S.label).trim() : "";
  const m = /^(\d{1,2})\.\s*(\d{1,2})\.?\s*(\d{4}|\d{2})?\b/.exec(raw);
  const day = m ? Number(m[1]) : 0, mon = m ? Number(m[2]) : 0;
  const ok = day >= 1 && day <= 31 && mon >= 1 && mon <= 12;
  const year = ok && m[3] ? (m[3].length === 2 ? "20" + m[3] : m[3]) : "";
  const long = ok ? `${day}. ${MON[mon - 1]}${year ? " " + year : ""}` : raw;
  const W = 560, pad = 32, TW = 112, TH = 124, band = 34, colX = pad + TW + 28, colW = W - colX - pad;

  const wrap = (s, size, fam, w, spc) => {
    const out = []; let cur = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = cur ? cur + " " + wd : wd;
      if (cur && UI.measure(nx, size, fam, spc) > w) { out.push(cur); cur = wd; } else cur = nx;
    }
    if (cur) out.push(cur);
    return out.length ? out : [""];
  };
  const labU = label.toUpperCase();
  const labSize = labU ? UI.fitSize(labU, colW, 20, 16, UI.F.bold, 0.14) : 0;
  const labLines = labU ? (UI.measure(labU, labSize, UI.F.bold, 0.14) > colW ? wrap(labU, labSize, UI.F.bold, colW, 0.14).slice(0, 2) : [labU]) : [];
  const labLh = Math.round(labSize * 1.3);
  const dSize = UI.fitSize(long, colW, 48, 30, UI.F.bold);
  const dLines = UI.measure(long, dSize, UI.F.bold) > colW ? wrap(long, dSize, UI.F.bold, colW).slice(0, 2) : [long];
  const dLh = Math.round(dSize * 1.12);
  const colH = labLines.length * labLh + (labLines.length ? 8 : 0) + dLines.length * dLh + 14 + 3;
  const H = Math.max(TH, colH) + pad * 2;

  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);

  /* the leaf: month band + body; the body flips down from the band's hinge */
  const ty = (H - TH) / 2;
  const leaf = UI.el({ left: pad + "px", top: ty + "px", width: TW + "px", height: TH + "px", perspective: "600px" }, card);
  const body = UI.el({ left: "0px", top: "0px", width: TW + "px", height: TH + "px", boxSizing: "border-box", borderRadius: T.r.md + "px",
    background: "rgba(255,255,255,.07)", border: `1px solid ${T.line}`, overflow: "hidden", transformOrigin: "50% 0" }, leaf);
  const head = UI.el({ left: "0px", top: "0px", width: TW + "px", height: band + "px", background: T.accent }, body);
  if (ok) {
    UI.text(head, MON[mon - 1].slice(0, 3).toUpperCase(), { left: "0px", top: "0px", width: TW + "px", height: band + "px", lineHeight: band + "px",
      textAlign: "center", fontSize: "17px", letterSpacing: "0.16em", color: "#111" });
    const dsz = UI.fitSize(String(day), TW - 20, 60, 30, UI.F.bold);
    UI.text(body, String(day), { left: "0px", top: band + "px", width: TW + "px", height: (TH - band) + "px", lineHeight: (TH - band) + "px",
      textAlign: "center", fontSize: dsz + "px", fontVariantNumeric: "tabular-nums", letterSpacing: "-0.01em" });
  } else {
    UI.icon(body, "calendar", (TW - 40) / 2, band + (TH - band - 40) / 2, 40, T.ink2, 2);
  }
  /* two binder rings on the hinge */
  [0.3, 0.7].forEach((f) => UI.el({ left: (TW * f - 4) + "px", top: "-6px", width: "8px", height: "14px", borderRadius: "4px",
    background: T.surfaceSolid, border: `1px solid ${T.line}` }, leaf));

  /* the column */
  const cy = (H - colH) / 2;
  const labEls = labLines.map((s, i) => UI.text(card, s, { left: colX + "px", top: (cy + i * labLh) + "px", fontSize: labSize + "px",
    letterSpacing: "0.14em", color: T.ink2 }));
  const dy = cy + labLines.length * labLh + (labLines.length ? 8 : 0);
  const dEls = dLines.map((s, i) => UI.text(card, s, { left: colX + "px", top: (dy + i * dLh) + "px", fontSize: dSize + "px",
    lineHeight: dLh + "px", fontVariantNumeric: "tabular-nums", letterSpacing: "-0.005em" }));
  const ulW = Math.min(colW, 64);
  const ul = UI.hairline(card, colX, dy + dLines.length * dLh + 14, ulW, { h: 3, color: T.accent });

  /* choreography: card rises, the leaf flips down, label wipes, the date lands on the word */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.55 });
  tl.fromTo(body, { rotationX: -100, opacity: 0 }, { rotationX: 0, opacity: 1, duration: 0.75, ease: "expo.out", immediateRender: false }, t.inAt + 0.1);
  tl.set(body, { opacity: 0 }, 0);
  labEls.forEach((e, i) => UI.enter(tl, e, t.inAt + 0.14 + i * 0.06, "mask", { d: 0.5 }));
  const land = UI.beats(1, Math.max(t.inAt + 0.2, t.imp - 0.3), t.exitAt - 0.6)[0];
  dEls.forEach((e, i) => UI.enter(tl, e, land + i * 0.08, "rise", { d: 0.55, dy: 14 }));
  tl.fromTo(ul, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, land + 0.25);
  tl.set(ul, { scaleX: 0 }, 0);
  UI.drift(tl, G, t.imp + 0.6, t.exitAt);
  UI.leave(tl, card);
};
