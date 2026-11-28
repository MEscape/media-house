/* sc_search: a generic, invented search interface (light UI), full screen. Spec:
   {query, suggestions?: [..], result?: {title, url, sub}, beats?: [type, submit, open]}
   Cause and effect, in order: the window settles, the field takes focus (ring), the query is typed
   with a live caret, suggestions drop down while typing (typed part light, completion bold), the
   cursor travels to the suggestion and clicks (ripple), a load bar runs, the field slides up and
   the result lands; the cursor opens it (ripple), the title is highlighted and the camera pushes
   into the result.  No real brand: neutral UI with its own mark. */
SKINS.sc_search = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const query = String(S.query || "");
  const sugg = (Array.isArray(S.suggestions) && S.suggestions.length ? S.suggestions : [query]).map(String).filter(Boolean).slice(0, 5);
  if (!sugg.length) sugg.push(query);
  const res = S.result && (S.result.title || S.result.url) ? S.result : null;
  const low = (s) => s.toLocaleLowerCase("de");
  let pick = sugg.findIndex((s) => low(s) === low(query));
  if (pick < 0) pick = 0;
  const picked = sugg[pick];
  const prefixLen = (a, b) => { let i = 0; while (i < a.length && i < b.length && low(a[i]) === low(b[i])) i++; return i; };

  /* ---------- timing: type -> submit -> open; compressed to fit short clips ---------- */
  const nCh = Array.from(query).length;
  const typeD = Math.min(2.0, Math.max(0.7, nCh * 0.055));
  const bs = (S.beats || []).map(Number).filter(isFinite);
  let b0 = bs[0] != null ? Math.max(bs[0], t.inAt + 0.45) : t.inAt + 0.55;
  let te = b0 + typeD;
  let b1 = bs[1] != null ? Math.max(bs[1], te + 0.45) : te + 0.8;
  let b2 = res ? (bs[2] != null ? Math.max(bs[2], b1 + 1.0) : b1 + 1.35) : b1;
  const need = (res ? b2 + 1.0 : b1 + 1.2);
  if (need > t.exitAt) {                           // squeeze every offset into the clip
    const k = Math.max(0.35, (t.exitAt - t.inAt - (res ? 1.0 : 1.2)) / (need - (res ? 1.0 : 1.2) - t.inAt));
    const sq = (v) => t.inAt + (v - t.inAt) * k;
    b0 = sq(b0); te = sq(te); b1 = sq(b1); b2 = sq(b2);
  }

  /* ---------- stage ---------- */
  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });  // the channel ground (dark grid, ember glow); the window stays light UI
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "0 0" }, root);
  const WX = 200, WY = 104, WW = 1520, WH = 872;
  const win = UI.el({ left: WX + "px", top: WY + "px", width: WW + "px", height: WH + "px", borderRadius: "20px", background: L.card,
    boxShadow: "0 50px 120px rgba(22,28,45,.16), 0 12px 32px rgba(22,28,45,.08), 0 0 0 1px rgba(22,28,45,.06)", overflow: "hidden" }, cam);
  /* chrome: three neutral dots, a blank tab pill, a hairline */
  [0, 1, 2].forEach((i) => UI.el({ left: (28 + i * 24) + "px", top: "24px", width: "13px", height: "13px", borderRadius: "50%", background: "#E1E4EA" }, win));
  UI.el({ left: (WW / 2 - 180) + "px", top: "16px", width: "360px", height: "30px", borderRadius: "15px", background: "#F1F2F5" }, win);
  UI.el({ left: "0px", top: "62px", width: WW + "px", height: "1px", background: L.line }, win);
  const load = UI.el({ left: "0px", top: "61px", width: WW + "px", height: "3px", background: L.focus, transformOrigin: "0 50%", opacity: 0 }, win);

  /* the mark: an invented neutral logo (rounded square, search glyph) */
  const FW = 1040, FX = (WW - FW) / 2, FH = 84, FY0 = 352, FY1 = 108;
  const mark = UI.el({ left: (WW / 2 - 36) + "px", top: "224px", width: "72px", height: "72px", borderRadius: "20px",
    background: `linear-gradient(145deg, #4C82FF, ${L.focus})`, boxShadow: "0 12px 26px rgba(47,107,255,.32)" }, win);
  UI.icon(mark, "search", 18, 18, 36, "#FFFFFF", 2.6);

  /* field group (field + dropdown) moves up on submit */
  const grp = UI.el({ left: FX + "px", top: FY0 + "px", width: FW + "px", height: "600px" }, win);
  const field = UI.el({ left: "0px", top: "0px", width: FW + "px", height: FH + "px", borderRadius: FH / 2 + "px", background: "#FFFFFF",
    boxSizing: "border-box", border: `1px solid ${L.line}`, boxShadow: "0 6px 18px rgba(22,28,45,.07)" }, grp);
  const ring = UI.el({ left: "-5px", top: "-5px", width: (FW + 10) + "px", height: (FH + 10) + "px", borderRadius: (FH / 2 + 5) + "px", boxSizing: "border-box",
    border: `2px solid ${L.focus}`, boxShadow: "0 0 0 6px rgba(47,107,255,.12)", opacity: 0 }, grp);
  UI.icon(field, "search", 30, (FH - 30) / 2, 30, L.ink3, 2.2);
  /* typed line: text span + inline caret (the caret follows the text without measuring) */
  /* the typed line scrolls like a real field: left-aligned while it fits, then the end (caret) stays in view */
  const qSize = UI.fitSize(query, FW - 140, 34, 26, UI.F.regular);
  const line = UI.el({ left: "80px", top: "0px", width: (FW - 120) + "px", height: FH + "px", overflow: "hidden" }, field);
  const inner = UI.el({ left: "auto", right: "0px", top: "0px", minWidth: "100%", width: "max-content", height: FH + "px", display: "flex", alignItems: "center",
    whiteSpace: "pre", fontFamily: UI.F.regular, fontSize: qSize + "px", color: L.ink }, line);
  const typed = document.createElement("span"); inner.appendChild(typed);
  const car = document.createElement("span"); inner.appendChild(car);
  Object.assign(car.style, { display: "inline-block", width: "3px", height: Math.round(qSize * 1.18) + "px", marginLeft: "2px", flex: "none", background: L.focus, borderRadius: "2px", opacity: 0 });
  const swap = UI.text(field, picked, { left: "80px", top: "0px", width: (FW - 120) + "px", lineHeight: FH + "px", fontFamily: UI.F.regular, fontSize: qSize + "px", color: L.ink,
    overflow: "hidden", textOverflow: "ellipsis", opacity: 0 });

  /* dropdown */
  const rowH = 64, ddY = FH + 10, ddH = 16 + sugg.length * rowH;
  const dd = UI.el({ left: "0px", top: ddY + "px", width: FW + "px", height: ddH + "px", borderRadius: "18px", background: "#FFFFFF",
    boxShadow: "0 24px 60px rgba(22,28,45,.14), 0 0 0 1px rgba(22,28,45,.06)", overflow: "hidden", transformOrigin: "50% 0" }, grp);
  const rows = sugg.map((s, i) => {
    const r = UI.el({ left: "0px", top: (8 + i * rowH) + "px", width: FW + "px", height: rowH + "px" }, dd);
    const hov = UI.el({ left: "8px", top: "2px", width: (FW - 16) + "px", height: (rowH - 4) + "px", borderRadius: "12px", background: "#EEF2FB", opacity: 0 }, r);
    UI.icon(r, "search", 32, (rowH - 24) / 2, 24, L.ink3, 2);
    const tx = UI.el({ left: "80px", top: "0px", width: (FW - 120) + "px", height: rowH + "px", lineHeight: rowH + "px", whiteSpace: "nowrap", overflow: "hidden",
      textOverflow: "ellipsis", fontSize: "29px", color: L.ink }, r);
    tx.style.position = "absolute";
    const k = prefixLen(s, query);
    const a = document.createElement("span"); a.textContent = s.slice(0, k); a.style.fontFamily = UI.F.regular; a.style.color = L.ink2;
    const bb = document.createElement("span"); bb.textContent = s.slice(k); bb.style.fontFamily = UI.F.bold;
    tx.appendChild(a); tx.appendChild(bb);
    return { r, hov };
  });

  /* results (after submit) */
  const RY = FY1 + FH + 52, RX = FX;
  let card = null, titleSpan = null, resH = 0, skel = [];
  if (res) {
    const pad = 28, url = String(res.url || ""), title = String(res.title || ""), sub = res.sub ? String(res.sub) : "";
    const tSize = UI.fitSize(title, (FW - pad * 2) * 2, 40, 28, UI.F.bold);
    const tLines = UI.measure(title, tSize, UI.F.bold) * 1.06 > FW - pad * 2 ? 2 : 1;
    resH = pad + 34 + 14 + tLines * Math.round(tSize * 1.25) + (sub ? 14 + 2 * 36 : 0) + pad - 4;
    card = UI.el({ left: RX - pad + "px", top: RY + "px", width: (FW + pad * 2) + "px", height: resH + "px", borderRadius: "18px", boxSizing: "border-box" }, win);
    const cardBg = UI.el({ left: "0px", top: "0px", width: "100%", height: "100%", borderRadius: "18px", background: "#FFFFFF",
      boxShadow: "0 30px 70px rgba(22,28,45,.16), 0 0 0 1px rgba(22,28,45,.07)", opacity: 0 }, card);
    card._bg = cardBg;
    const fav = UI.el({ left: pad + "px", top: pad + "px", width: "34px", height: "34px", borderRadius: "50%", background: "#EEF1F6" }, card);
    UI.icon(fav, "globe", 7, 7, 20, L.ink2, 1.8);
    UI.text(card, url, { left: (pad + 48) + "px", top: (pad + 2) + "px", width: (FW - 60) + "px", overflow: "hidden", textOverflow: "ellipsis",
      fontFamily: UI.F.regular, fontSize: "23px", color: L.ink2, lineHeight: "30px" });
    const tBox = UI.el({ left: pad + "px", top: (pad + 48) + "px", width: (FW - pad * 2 + 40) + "px", fontFamily: UI.F.bold, fontSize: tSize + "px",
      lineHeight: Math.round(tSize * 1.25) + "px", color: L.ink, whiteSpace: "normal" }, card);
    titleSpan = document.createElement("span"); titleSpan.textContent = title; tBox.appendChild(titleSpan);
    Object.assign(titleSpan.style, { backgroundImage: `linear-gradient(${T.accent}, ${T.accent})`, backgroundRepeat: "no-repeat",
      backgroundPosition: "0 88%", backgroundSize: "0% 38%", boxDecorationBreak: "clone", WebkitBoxDecorationBreak: "clone" });
    if (sub) UI.el({ left: pad + "px", top: (pad + 48 + tLines * Math.round(tSize * 1.25) + 12) + "px", width: (FW - pad * 2) + "px", fontFamily: UI.F.regular,
      fontSize: "24px", lineHeight: "36px", color: L.ink2, whiteSpace: "normal", maxHeight: "72px", overflow: "hidden" }, card).textContent = sub;
  }
  /* neutral skeleton results (no invented content) */
  let sy = res ? RY + resH + 34 : RY;
  for (let i = 0; i < (res ? 2 : 3) && sy + 130 < WH - 24; i++, sy += 158) {
    const g = UI.el({ left: RX + "px", top: sy + "px", width: FW + "px", height: "130px" }, win);
    [[0, 0, 34, 34, 17], [48, 8, 220, 16, 8], [0, 52, 560, 26, 8], [0, 94, FW - 120, 16, 8]].forEach((b) =>
      UI.el({ left: b[0] + "px", top: b[1] + "px", width: b[2] + "px", height: b[3] + "px", borderRadius: b[4] + "px", background: "#EDEFF3" }, g));
    skel.push(g);
  }

  /* ---------- choreography ---------- */
  /* camera: gentle dolly about the centre, then a push into the opened result */
  const camAt = (s, fx, fy, sx, sy2) => ({ scale: s, x: sx - s * fx, y: sy2 - s * fy });
  tl.set(cam, camAt(1, 960, 540, 960, 540), 0);
  const pushAt = res ? b2 + 0.15 : b1 + 0.6;
  tl.to(cam, Object.assign(camAt(1.025, 960, 540, 960, 540), { duration: Math.max(0.3, pushAt - t.inAt), ease: "sine.inOut" }), t.inAt);
  {
    const fx = res ? WX + RX + FW / 2 : WX + FX + FW / 2, fy = res ? WY + RY + resH / 2 : WY + FY1 + FH / 2;
    tl.to(cam, Object.assign(camAt(res ? 1.2 : 1.12, fx, fy, 960, 560), { duration: Math.max(0.4, t.exitAt - pushAt + t.ex), ease: "power2.inOut" }), pushAt);
  }
  /* window settles */
  tl.fromTo(win, { opacity: 0, y: 40, scale: 0.985 }, { opacity: 1, y: 0, scale: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt);
  tl.set(win, { opacity: 0 }, 0);
  /* focus: ring + caret blink before typing */
  tl.fromTo(ring, { opacity: 0, scale: 1.02 }, { opacity: 1, scale: 1, duration: 0.35, ease: "power3.out", immediateRender: false }, b0 - 0.3);
  tl.set(ring, { opacity: 0 }, 0);
  for (let x = b0 - 0.3, i = 0; x < b1; x += 0.5, i++) tl.set(car, { opacity: (x < b0 || x > te) ? (i % 2 ? 0 : 1) : 1 }, x);
  tl.set(car, { opacity: 0 }, 0); tl.set(car, { opacity: 0 }, b1);
  /* typing (deterministic per-character rhythm: slight variation without randomness) */
  const chars = Array.from(query), st = { k: 0 };
  typed.textContent = "";
  tl.fromTo(st, { k: 0 }, { k: chars.length, duration: te - b0, ease: "none", immediateRender: false,
    onUpdate: () => { typed.textContent = chars.slice(0, Math.floor(st.k + 0.0001)).join(""); } }, b0);
  /* dropdown opens a third of the way in, rows cascade */
  const ddAt = b0 + (te - b0) * 0.33;
  tl.fromTo(dd, { opacity: 0, scaleY: 0.92, y: -8 }, { opacity: 1, scaleY: 1, y: 0, duration: 0.4, ease: "expo.out", immediateRender: false }, ddAt);
  tl.set(dd, { opacity: 0 }, 0);
  rows.forEach((r, i) => UI.enter(tl, r.r, ddAt + 0.05 + i * 0.05, "rise", { d: 0.35, dy: 6 }));
  /* cursor: in from the lower right, onto the picked suggestion, click; then onto the result */
  const tip = (x, y) => [x - 7, y - 4];
  const sx = FX + 420, syy = FY0 + ddY + 8 + pick * rowH + rowH / 2;
  const path = [[...tip(WW - 140, WH - 90), te - 0.35], [...tip(sx, syy), b1 - 0.08]];
  const clicks = [[sx, syy, b1]];
  if (res) { const rx = RX + 260, ry = RY + 28 + 48 + 22; path.push([...tip(rx, ry), b2 - 0.08]); clicks.push([rx, ry, b2]); }
  const cur = UI.cursor(tl, win, path, [], { size: 36 });
  /* ripples need the field's later position: draw them in window space */
  clicks.forEach((c) => {
    const r = UI.el({ left: (c[0] - 26) + "px", top: (c[1] - 26) + "px", width: "52px", height: "52px", borderRadius: "50%", background: "rgba(47,107,255,.18)",
      border: `2px solid ${L.focus}`, boxSizing: "border-box", opacity: 0 }, win);
    tl.fromTo(r, { opacity: 0.95, scale: 0.3 }, { opacity: 0, scale: 1.5, duration: 0.5, ease: "expo.out", immediateRender: false }, c[2]);
    tl.to(cur, { scale: 0.86, duration: 0.07, ease: "power2.out" }, c[2] - 0.07);
    tl.to(cur, { scale: 1, duration: 0.14, ease: "power2.out" }, c[2]);
  });
  tl.to(cur, { opacity: 0, duration: 0.3, ease: "power2.in" }, (res ? b2 : b1) + 0.45);
  /* hover the picked row as the cursor arrives, press on click */
  tl.fromTo(rows[pick].hov, { opacity: 0 }, { opacity: 1, duration: 0.2, ease: "power2.out", immediateRender: false }, b1 - 0.3);
  tl.set(rows[pick].hov, { opacity: 0 }, 0);
  tl.to(rows[pick].hov, { background: "#DCE6FB", duration: 0.08 }, b1 - 0.02);
  /* submit: dropdown closes, field shows the picked text, load bar runs, field slides up */
  tl.to(dd, { opacity: 0, y: -6, duration: 0.18, ease: "power2.in" }, b1 + 0.1);
  if (picked !== query) { tl.set(line, { opacity: 0 }, b1 + 0.06); tl.set(swap, { opacity: 1 }, b1 + 0.06); }
  tl.to(ring, { opacity: 0, duration: 0.25 }, b1 + 0.15);
  tl.fromTo(load, { opacity: 1, scaleX: 0 }, { opacity: 1, scaleX: 1, duration: 0.55, ease: "power2.inOut", immediateRender: false }, b1 + 0.08);
  tl.to(load, { opacity: 0, duration: 0.2 }, b1 + 0.63);
  tl.to(grp, { y: FY1 - FY0, duration: 0.6, ease: "power3.inOut" }, b1 + 0.18);
  tl.to(mark, { opacity: 0, scale: 0.8, y: -40, duration: 0.35, ease: "power2.in" }, b1 + 0.14);
  if (card) UI.enter(tl, card, b1 + 0.55, "rise", { d: 0.55, dy: 18 });
  skel.forEach((g, i) => UI.enter(tl, g, b1 + 0.65 + i * 0.08, "rise", { d: 0.5, dy: 16 }));
  /* open: the result lifts onto a card, its title is highlighted, the rest steps back */
  if (card) {
    tl.fromTo(card._bg, { opacity: 0 }, { opacity: 1, duration: 0.45, ease: "power3.out", immediateRender: false }, b2);
    tl.fromTo(card, { scale: 1 }, { scale: 1.015, duration: 0.5, ease: "power3.out", immediateRender: false }, b2);
    tl.fromTo(titleSpan, { backgroundSize: "0% 38%" }, { backgroundSize: "100% 38%", duration: 0.6, ease: "power2.inOut", immediateRender: false }, b2 + 0.12);
    skel.forEach((g) => tl.to(g, { opacity: 0.35, duration: 0.5, ease: "power2.out" }, b2 + 0.05));
  }
  /* exit */
  tl.to(win, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
