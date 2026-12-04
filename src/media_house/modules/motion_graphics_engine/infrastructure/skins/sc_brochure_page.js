/* sc_brochure_page: a printed page (the brochure, a flyer) in 3D, the offer circled. Spec: {chip?, label?, hl?:[x,y,w,h], zoom?, beats?}
   hl: the marked block as 0-1 fractions of the page.  The page swings in tilted, slowly zooms into the
   block while a red marker draws round it, a yellow chip comes from the left (the shop / date), a red
   label from the right.  1 picture (the page).  Full-screen on the grid ground. */
SKINS.sc_brochure_page = (P, K, tl) => {
  const C = P.colors, S = (P.content && P.content.scene) || {}, T = K.timing(0.5), W = P.w, H = P.h, d = P.duration;
  K.ground(tl, T.imp * 0.3, T);
  const pw = 800, ph = 1128, sc = Math.min(1.12, (H * 0.62) / ph);
  const page = SH.box(W / 2, H * 0.5, pw * sc, ph * sc, { transformOrigin: "50% 50%", boxShadow: "0 50px 90px rgba(0,0,0,.6)", borderRadius: "14px", overflow: "hidden", background: "#fff" });
  if (P.images.length) page.style.background = "#fff url(" + P.images[0] + ") center / 100% 100% no-repeat";
  const R = (S.hl && S.hl.length === 4 ? S.hl : [0.1, 0.35, 0.8, 0.3]).map(Number);
  const rx = R[0] * pw, ry = R[1] * ph, rw = R[2] * pw, rh = R[3] * ph, per = 2 * (rw + rh);
  const layer = K.div({ left: "0px", top: "0px", width: "100%", height: "100%" }, page);
  const sv = K.svg("svg", { width: "100%", height: "100%", viewBox: "0 0 " + pw + " " + ph, style: "position:absolute;left:0;top:0" }, layer);
  const rect = K.svg("rect", { x: rx, y: ry, width: rw, height: rh, rx: 26, fill: "none", stroke: C.red, "stroke-width": 12, "stroke-dasharray": per, "stroke-dashoffset": per }, sv);
  gsap.set(page, { transformPerspective: 1600 });
  SH.pop(tl, page, { y: 1300, rotationX: 42, rotationZ: -7 }, { y: 0, rotationX: 6, rotationZ: -1.5, duration: 0.8, ease: "expo.out" }, 0.0);
  const hold = Math.max(0.5, d - 0.9 - T.ex);
  tl.set(page, { transformOrigin: ((rx + rw / 2) / pw * 100) + "% " + ((ry + rh / 2) / ph * 100) + "%" }, 0.9);
  /* the marked block fills about 85 % of the page's width: a big block zooms little, a small one more */
  const zoom = Number(S.zoom) || Math.max(1.15, Math.min(2.0, 0.85 / Math.max(R[2], R[3] * (ph / pw) * 0.9)));
  tl.to(page, { scale: zoom, y: 100, duration: hold, ease: "power2.inOut" }, 0.95);
  const mk = S.beats && S.beats.length ? Number(S.beats[0]) : 1.0;
  tl.to(rect, { strokeDashoffset: 0, duration: 0.55, ease: "power2.out" }, mk);
  tl.to(page, { rotationZ: 1.5, duration: hold, ease: "sine.inOut" }, 0.9);
  if (S.chip) {
    const text = String(S.chip).toUpperCase();
    const ch = SH.chip(text, W / 2, H * 0.11, Math.min(W * 0.92, 140 + text.length * 48), 130, C.yellow, "#14141c", 78, K.stage);
    SH.pop(tl, ch, { x: -1300, rotation: -6 }, { x: 0, rotation: -2, duration: 0.55, ease: "back.out(1.5)" }, 0.25);
    tl.to(ch, { autoAlpha: 0, y: "+=60", duration: T.ex, ease: "power2.in" }, T.exitAt);
  }
  if (S.label) {
    const text = String(S.label).toUpperCase();
    const lb = SH.chip(text, W / 2, H * 0.89, Math.min(W * 0.94, 140 + text.length * 52), 120, C.red, "#fff", 84, K.stage);
    SH.pop(tl, lb, { x: 1300, rotation: 5 }, { x: 0, rotation: 1.5, duration: 0.5, ease: "back.out(1.4)" }, 1.1);
    tl.to(lb, { autoAlpha: 0, y: "+=60", duration: T.ex, ease: "power2.in" }, T.exitAt);
  }
  tl.to(page, { y: "+=900", rotationX: -20, autoAlpha: 0, duration: T.ex, ease: "power2.in" }, T.exitAt);
};
