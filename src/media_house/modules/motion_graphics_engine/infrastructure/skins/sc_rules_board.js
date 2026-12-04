/* sc_rules_board: what is allowed and what is not, one row per spoken rule.  Spec: {title?, rows:[{ok: bool, text}] (up to 4), beats?}
   Every row is the speaker's own run of words (never a paraphrase): a green tick for what is allowed, a red cross for what is not.
   The rows slam in from the sides on the words that say them, a verdict ring pulses on the tick or cross.  A small title chip
   (the class: "P1") rides on top.  Full-screen on the grid ground; the caption band
   (60-74 %) and the bottom 12 % stay empty, so the rows sit in the upper half. */
SKINS.sc_rules_board = (P, K, tl) => {
  const C = P.colors, S = (P.content && P.content.scene) || {}, T = K.timing(0.5), W = P.w, H = P.h;
  const rows = (S.rows || []).slice(0, 4), n = rows.length;
  if (!n) return;
  K.ground(tl, T.imp * 0.3, T);
  if (S.title) {
    const title = String(S.title).toUpperCase(), sz = SH.fit(title, W * 0.5, 130, 60, "heavy");
    const hd = SH.box(W / 2, H * 0.085, Math.min(W * 0.62, title.length * sz * 0.62 + 140), sz + 60, SH.txt(sz, "#14141c", { background: C.yellow, borderRadius: "30px",
      lineHeight: (sz + 60) + "px", boxShadow: "0 14px 0 rgba(0,0,0,.45)" }, "heavy"));
    hd.textContent = title;
    SH.pop(tl, hd, { y: -300, autoAlpha: 0, rotation: -8 }, { y: 0, autoAlpha: 1, rotation: -3, duration: 0.45, ease: "back.out(1.7)" }, 0.05);
    tl.to(hd, { y: -300, autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
  }
  const rh = 250, gap = 34, total = n * rh + (n - 1) * gap, top = H * 0.4 - total / 2 + (S.title ? 70 : 0);
  const t = SH.beats(n, 0.45, Math.max(1.0, T.exitAt - 0.9));
  rows.forEach((r, i) => {
    const ok = r.ok !== false, y = top + i * (rh + gap) + rh / 2, col = ok ? "#1faa59" : C.red;
    const card = SH.box(W / 2, y, W * 0.92, rh, { background: "rgba(255,255,255,.96)", borderRadius: "38px", boxShadow: "0 18px 0 rgba(0,0,0,.45)", border: "10px solid " + col, boxSizing: "border-box" });
    const mark = SH.box(rh / 2 + 6, rh / 2 - 6, rh - 66, rh - 66, { background: col, borderRadius: "50%" }, card);
    mark.innerHTML = '<svg width="100%" height="100%" viewBox="0 0 100 100" style="position:absolute;left:0;top:0"><path d="' + (ok ? "M24 52 L43 70 L77 30" : "M28 28 L72 72 M72 28 L28 72") + '" fill="none" stroke="#fff" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    const text = String(r.text || "").toUpperCase(), tw = W * 0.92 - rh - 70;
    const sz = Math.min(76, SH.fit(text, tw * 1.7, 76, 34, "heavy"));
    const tx = K.div(SH.txt(sz, "#14141c", { left: (rh + 18) + "px", top: "0px", width: tw + "px", height: "100%", display: "flex", alignItems: "center", textAlign: "left",
      whiteSpace: "normal", lineHeight: 1.05, boxSizing: "border-box" }, "heavy"), card);
    tx.textContent = text;
    const side = i % 2 ? 1 : -1;
    SH.pop(tl, card, { x: side * 1300, autoAlpha: 0, rotation: side * 8 }, { x: 0, autoAlpha: 1, rotation: side * -1.2, duration: 0.5, ease: "back.out(1.4)" }, t[i]);
    SH.shake(tl, t[i] + 0.3, ok ? 6 : 14, 0.16);
    const ring = SH.box(rh / 2 + 6, rh / 2 - 6, rh - 66, rh - 66, { border: "10px solid " + col, borderRadius: "50%", boxSizing: "border-box" }, card);
    SH.pop(tl, ring, { scale: 1, autoAlpha: 0.9 }, { scale: 2.1, autoAlpha: 0, duration: 0.5, ease: "power2.out" }, t[i] + 0.3);
    tl.to(card, { x: -side * 1300, autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt - 0.04 * i);
  });
};
