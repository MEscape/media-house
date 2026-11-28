/* sc_calendar_tear: a tear-off desk calendar; day sheets come off one by one to show time
   passing. Spec: {pages: [{day, month?, weekday?} | "Sa 28. Dez"], label?, beats?}
   Sheets are clean paper (accent header with the month, the day set large, the weekday below)
   in a dark card.  beats: the moments the speech reaches the 2nd, 3rd ... page; on each the top
   sheet lifts, tips and falls away with a fade (no bounce).  At most the last 10 pages. */
SKINS.sc_calendar_tear = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const parse = (pg) => {
    if (pg && typeof pg === "object") return { day: String(pg.day == null ? "" : pg.day).trim(), month: String(pg.month || "").trim(), weekday: String(pg.weekday || "").trim() };
    const s = String(pg == null ? "" : pg).trim(), m = s.match(/(\d{1,2})\.?/);
    if (!m) return { day: s, month: "", weekday: "" };
    const before = s.slice(0, m.index).replace(/[,.]/g, " ").trim(), after = s.slice(m.index + m[0].length).replace(/^[\s.,]+|[\s.,]+$/g, "");
    return { day: m[1], month: after, weekday: before };
  };
  const pages = (S.pages || []).map(parse).filter((p) => p.day || p.month).slice(-10);
  if (!pages.length) pages.push({ day: "", month: "", weekday: "" });
  const n = pages.length, label = S.label ? String(S.label).trim() : "";
  const W = 560, pad = 32, PW = 336, PH = 352, HH = 76;
  const headH = label ? 76 : 32;
  const H = headH + 12 + PH + 14 + 36;
  const R = UI.room(W, H), G = R.g, right = P.side !== "left";
  const card = UI.panel(G, 0, 0, W, H);
  let lab = null;
  if (label) {
    let s = label; while (s.length > 1 && UI.measure(s.toUpperCase() + "…", 20, UI.F.bold, 0.14) > W - pad * 2) s = s.slice(0, -1).trimEnd();
    lab = UI.label(card, s === label ? s : s + "…", pad, 30, { size: 20, color: T.ink2 });
  }
  const px = (W - PW) / 2, py = headH + 12;
  /* the stack's thickness under the sheets */
  [10, 5].forEach((o, k) => UI.el({ left: (px + o * 0.6) + "px", top: (py + o) + "px", width: (PW - o * 1.2) + "px", height: PH + "px", borderRadius: T.r.md + "px",
    background: k ? "#E9EBEF" : "#D9DCE2", boxShadow: k ? "none" : T.shadowSoft }, card));
  const fit = (s, w, max, min, fam, tr) => UI.fitSize(s, w, max, min, fam, tr);
  const sheet = (pg) => {
    const g = UI.el({ left: px + "px", top: py + "px", width: PW + "px", height: PH + "px", borderRadius: T.r.md + "px", background: L.card, overflow: "hidden",
      boxShadow: "0 2px 0 rgba(0,0,0,.06)", transformOrigin: "50% 0%" });
    card.appendChild(g);
    const head = UI.el({ left: "0px", top: "0px", width: PW + "px", height: HH + "px", background: T.accent }, g);
    const mon = pg.month.toUpperCase();
    if (mon) { const ms = fit(mon, PW - 48, 26, 14, UI.F.bold, 0.14); UI.text(head, mon, { left: "0px", width: PW + "px", textAlign: "center", top: (HH - ms * 1.2) / 2 + 6 + "px",
      fontSize: ms + "px", lineHeight: (ms * 1.2) + "px", letterSpacing: "0.14em", color: "#111" }); }
    const ds = fit(pg.day, PW - 48, 168, 48, UI.F.bold, -0.02);
    const wk = pg.weekday.toUpperCase();
    const body = PH - HH, blockH = ds * 1.0 + (wk ? 40 : 0), by = HH + (body - blockH) / 2 - 4;
    UI.text(g, pg.day, { left: "0px", width: PW + "px", textAlign: "center", top: by + "px", fontSize: ds + "px", lineHeight: ds + "px", color: L.ink,
      letterSpacing: "-0.02em", fontVariantNumeric: "tabular-nums" });
    if (wk) { const ws = fit(wk, PW - 48, 22, 13, UI.F.bold, 0.14); UI.text(g, wk, { left: "0px", width: PW + "px", textAlign: "center", top: (by + ds + 14) + "px",
      fontSize: ws + "px", letterSpacing: "0.14em", color: L.ink2 }); }
    return g;
  };
  const sheets = [];
  for (let i = n - 1; i >= 0; i--) sheets[i] = sheet(pages[i]);   // page 0 last = on top
  /* binding rings over the top edge */
  const rings = [PW * 0.28, PW * 0.72].map((x) => UI.el({ left: (px + x - 7) + "px", top: (py - 14) + "px", width: "14px", height: "30px", borderRadius: "7px",
    background: "#2A2C33", boxShadow: "inset 0 -2px 0 rgba(255,255,255,.12)" }, card));

  /* choreography: card rises, the stack settles; each tear: lift + tip, then fall away */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  if (lab) UI.enter(tl, lab, t.inAt + 0.1, "mask", { d: 0.5 });
  tl.fromTo(sheets[0], { y: 10 }, { y: 0, duration: 0.6, ease: "expo.out", immediateRender: false }, t.inAt + 0.08);
  const at = UI.beats(Math.max(0, n - 1), Math.max(t.imp, t.inAt + 0.5), t.exitAt - 0.7);
  const dir = right ? 1 : -1;
  for (let i = 0; i < n - 1; i++) {
    const s = sheets[i], b = at[i];
    tl.to(s, { y: -14, rotation: -2.5 * dir, duration: 0.16, ease: "power2.out" }, b);
    tl.to(s, { y: 190, x: 60 * dir, rotation: 16 * dir, duration: 0.55, ease: "power2.in" }, b + 0.16);
    tl.to(s, { opacity: 0, duration: 0.22, ease: "power1.in" }, b + 0.5);   // opaque while it uncovers the next sheet
  }
  rings.forEach((r) => UI.enter(tl, r, t.inAt + 0.2, "rise", { d: 0.4, dy: 6 }));
  UI.drift(tl, G, t.imp + 0.6, t.exitAt);
  UI.leave(tl, card);
};
