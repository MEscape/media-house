/* sc_logo_pop: a brand's logo as a sticker that slaps on when the brand is named. Spec: {corner?: "right"|"left", beats?}
   (1 picture: the logo).  It drops in from 2.6x with a spin, pulses while it stays and shrinks away.  A transparent overlay
   in the upper corner: over the speaker, over a calendar page, a brochure or a product card. */
SKINS.sc_logo_pop = (P, K, tl) => {
  const S = (P.content && P.content.scene) || {}, T = K.timing(0.4), W = P.w, H = P.h;
  if (!P.images.length) return;
  const left = S.corner === "left", size = Math.round(W * 0.46);
  const d = SH.box(left ? W * 0.27 : W * 0.73, H * 0.125, size, size, { filter: "drop-shadow(0 12px 16px rgba(0,0,0,.4))" });
  SH.pic(P.images[0], { left: "0px", top: "0px", width: "100%", height: "100%", borderRadius: "18px" }, d);
  const rot = left ? -7 : 7, at = Math.max(0, T.imp - 0.3);
  SH.pop(tl, d, { autoAlpha: 0, scale: 2.6, rotation: rot * 3 }, { autoAlpha: 1, scale: 1, rotation: rot, duration: 0.42, ease: "back.out(1.7)" }, at);
  K.alive(tl, d, { scale: 1.06 }, at + 0.5, T.exitAt, 0.5);
  tl.to(d, { autoAlpha: 0, scale: 0.4, rotation: rot - 25, duration: T.ex, ease: "power2.in" }, T.exitAt);
};
