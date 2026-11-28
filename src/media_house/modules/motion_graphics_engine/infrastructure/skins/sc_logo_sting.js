/* sc_logo_sting: a logo sting / bumper on the scene ground. Spec + 1 image (the logo):
   {eyebrow?, tagline?, beats?}
   The supplied logo, shown exactly as supplied (no edge, no recolour), opens from its centre line
   and settles; a soft light sweep crosses it once on the beat (default just after the impact) and
   only touches the logo's own pixels; an accent rule grows under it and the tagline rises.  The
   whole set dollies in slowly.  Optional texts collapse; without a tagline the rule still lands. */
SKINS.sc_logo_sting = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.4);
  const clip = (s, size, fam, w, track) => { s = String(s); if (UI.measure(s, size, fam, track) <= w) return s; while (s.length > 1 && UI.measure(s + "…", size, fam, track) > w) s = s.slice(0, -1); return s.trimEnd() + "…"; };
  const eyebrow = S.eyebrow ? String(S.eyebrow).trim() : "", tagline = S.tagline ? String(S.tagline).trim() : "";
  const root = UI.full().g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "50% 50%" }, root);
  UI.el({ left: "460px", top: "120px", width: "1000px", height: "760px", borderRadius: "50%",
    background: "radial-gradient(closest-side, rgba(255,255,255,.08), transparent 70%)" }, cam);
  /* vertical stack: eyebrow, logo box, rule, tagline (centred as a block) */
  const LW = 880, LH = 340, eyeH = eyebrow ? 64 : 0;
  const tagSize = tagline ? UI.fitSize(tagline, 1320, 40, 26, UI.F.regular) : 0;
  const tagH = tagline ? 40 + Math.round(tagSize * 1.3) : 0;
  const blockH = eyeH + LH + 44 + tagH;
  let y = Math.round((1080 - blockH) / 2);
  let eye = null;
  if (eyebrow) { eye = UI.label(cam, clip(eyebrow.toUpperCase(), 22, UI.F.bold, 1200, 0.14), 360, y, { size: 22, w: 1200, align: "center", color: T.ink2 }); y += eyeH; }
  const lx = (1920 - LW) / 2, ly = y;
  const logoBox = UI.el({ left: lx + "px", top: ly + "px", width: LW + "px", height: LH + "px" }, cam);
  const src = (P.images || [])[0];
  let img = null;
  if (src) {
    img = UI.el({ left: "0px", top: "0px", width: LW + "px", height: LH + "px", objectFit: "contain",
      filter: "drop-shadow(0 18px 36px rgba(0,0,0,.45))" }, logoBox, "img");
    img.src = src;
  }
  /* the sweep: a canvas over the logo; each frame draws the logo, keeps only a soft diagonal band */
  const cv = UI.el({ left: "0px", top: "0px", width: LW + "px", height: LH + "px" }, logoBox, "canvas");
  cv.width = LW; cv.height = LH;
  const cx = cv.getContext("2d"), sw = { p: -0.3 };
  const sweep = () => {
    cx.clearRect(0, 0, LW, LH);
    if (!img || !img.complete || !img.naturalWidth || sw.p <= -0.3 || sw.p >= 1.3) return;
    const s = Math.min(LW / img.naturalWidth, LH / img.naturalHeight), dw = img.naturalWidth * s, dh = img.naturalHeight * s;
    cx.globalCompositeOperation = "source-over";
    cx.drawImage(img, (LW - dw) / 2, (LH - dh) / 2, dw, dh);
    cx.globalCompositeOperation = "source-in";
    const x0 = sw.p * (LW + LH) - LH, g = cx.createLinearGradient(x0, 0, x0 + LH * 0.9, LH * 0.45);
    g.addColorStop(0, "rgba(255,255,255,0)"); g.addColorStop(0.5, "rgba(255,255,255,.55)"); g.addColorStop(1, "rgba(255,255,255,0)");
    cx.fillStyle = g; cx.fillRect(0, 0, LW, LH);
  };
  y += LH + 36;
  const rule = UI.el({ left: (960 - 36) + "px", top: y + "px", width: "72px", height: "4px", borderRadius: "2px", background: T.accent }, cam);
  let tag = null;
  if (tagline) tag = UI.text(cam, clip(tagline, tagSize, UI.F.regular, 1320), { left: "300px", width: "1320px", textAlign: "center", top: (y + 36) + "px",
    fontFamily: UI.F.regular, fontSize: tagSize + "px", color: T.ink2 });

  /* choreography */
  tl.set(logoBox, { opacity: 0 }, 0);
  tl.set(logoBox, { opacity: 1 }, t.inAt);
  tl.fromTo(logoBox, { clipPath: "inset(0 50% 0 50%)", scale: 0.97 }, { clipPath: "inset(0 0% 0 0%)", scale: 1, duration: 0.8, ease: "expo.out", immediateRender: false }, t.inAt);
  if (eye) UI.enter(tl, eye, t.inAt + 0.1, "rise", { d: 0.5, dy: 10 });
  tl.fromTo(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.55, ease: "expo.out", immediateRender: false }, t.inAt + 0.32);
  tl.set(rule, { scaleX: 0 }, 0);
  if (tag) UI.enter(tl, tag, t.inAt + 0.42, "rise", { d: 0.55, dy: 12 });
  const at = UI.beats(1, Math.max(t.imp + 0.25, t.inAt + 0.5), t.exitAt - 0.7)[0];
  tl.fromTo(sw, { p: -0.3 }, { p: 1.3, duration: 0.9, ease: "power2.inOut", immediateRender: false, onUpdate: sweep }, at);
  tl.fromTo(cam, { scale: 1 }, { scale: 1.03, duration: Math.max(0.1, t.exitAt - t.inAt), ease: "sine.inOut", immediateRender: false }, t.inAt);
  tl.to(cam, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
