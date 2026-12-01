/* sc_doc_cross: a form that gets crossed out, then the good news. Spec: {title, banner?, beats?}
   beats: [when the cross is drawn, when the banner pops].  The form flies in tilted, a red cross is
   drawn in two strokes, the screen shakes, a green banner ("KEIN SCHEIN NÖTIG") pops on.  Full-screen. */
SKINS.sc_doc_cross = (P, K, tl) => {
  const C = P.colors, S = (P.content && P.content.scene) || {}, T = K.timing(0.45), W = P.w, H = P.h;
  K.ground(tl, T.imp * 0.3, T);
  const card = SH.box(W / 2, H * 0.4, 760, 1000, { background: "#fff", borderRadius: "22px", boxShadow: "0 40px 70px rgba(0,0,0,.4)" });
  const title = String(S.title == null ? "" : S.title).toUpperCase();
  const ts = K.div(SH.txt(SH.fit(title, 640, 54, 30, "body"), "#14141c", { left: "0px", top: "46px", width: "100%", whiteSpace: "normal", lineHeight: 1.1, padding: "0 40px", boxSizing: "border-box" }), card);
  ts.textContent = title;
  for (let i = 0; i < 9; i++) K.div({ left: "60px", top: (300 + i * 62) + "px", width: (i % 3 === 2 ? 380 : 640) + "px", height: "16px", background: "#d6d6dc", borderRadius: "8px" }, card);
  K.div({ left: "540px", top: "780px", width: "150px", height: "150px", borderRadius: "50%", border: "10px solid #c9c9d2", boxSizing: "border-box" }, card);
  const x = K.div({ left: "0px", top: "0px", width: "100%", height: "100%" }, card);
  const sv = K.svg("svg", { width: 760, height: 1000, viewBox: "0 0 760 1000", style: "position:absolute;left:0;top:0" }, x);
  const stroke = (d) => K.svg("path", { d, stroke: C.red, "stroke-width": 46, "stroke-linecap": "round", fill: "none", "stroke-dasharray": 1000, "stroke-dashoffset": 1000 }, sv);
  const x1 = stroke("M70 150 L690 880"), x2 = stroke("M690 150 L70 880");
  SH.pop(tl, card, { y: 1400, rotation: 14, scale: 0.6 }, { y: 0, rotation: -3, scale: 1, duration: 0.65, ease: "back.out(1.4)" }, 0.02);
  const beats = S.beats || [];
  const tx = beats.length ? Number(beats[0]) : 0.8, bt = beats.length > 1 ? Number(beats[1]) : tx + 0.5;
  tl.to(x1, { strokeDashoffset: 0, duration: 0.22, ease: "power2.out" }, tx);
  tl.to(x2, { strokeDashoffset: 0, duration: 0.22, ease: "power2.out" }, tx + 0.2);
  SH.shake(tl, tx + 0.4, 14, 0.2);
  tl.to(card, { rotation: 2.5, duration: 0.8, ease: "sine.inOut", yoyo: true, repeat: 2 }, 0.9);
  let bn = null;
  if (S.banner) {
    const text = String(S.banner).toUpperCase();
    bn = SH.chip(text, W / 2, H * 0.78, Math.min(W * 0.94, 160 + text.length * 58), 190, "#1faa59", "#fff", 96, K.stage);
    SH.pop(tl, bn, { scale: 0, rotation: 10 }, { scale: 1, rotation: -2, duration: 0.55, ease: "elastic.out(1,0.55)" }, bt);
  }
  tl.to(bn ? [card, bn] : card, { y: "+=900", rotation: 12, autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
};
