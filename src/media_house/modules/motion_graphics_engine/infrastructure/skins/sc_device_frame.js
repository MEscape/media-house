/* sc_device_frame: a supplied picture (screenshot, recording still) shown inside a generic device
   frame beside the speaker.  Spec: {device?: "phone"|"laptop", caption?, eyebrow?}  + 1 picture
   Neutral hardware: a dark body with a fine bright edge, a camera pill (phone) or a hinge and base
   (laptop); the picture fills the screen (cover).  The device rises, the screen lights up, the
   picture pushes in very slowly during the hold.  caption / eyebrow: a quiet line below. */
SKINS.sc_device_frame = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const laptop = String(S.device || "").trim().toLowerCase() === "laptop";
  const caption = S.caption != null ? String(S.caption).trim() : "";
  const eyebrow = S.eyebrow != null ? String(S.eyebrow).trim() : "";
  const fit1 = (s, size, fam, w, sp) => { let x = String(s); while (x.length > 1 && UI.measure(x, size, fam, sp) > w) x = x.slice(0, -2) + "…"; return x; };

  const W = 600, capH = (caption ? 44 : 0) + (eyebrow ? 32 : 0), capGap = capH ? 28 : 0;
  /* device box */
  const dw = laptop ? 600 : 330, dh = laptop ? 400 : 680;
  const H = dh + capGap + capH;
  const R = UI.room(W, H), G = R.g;
  const right = P.side !== "left";
  const dx = laptop ? 0 : (right ? W - dw - 24 : 24);
  const dev = UI.el({ left: dx + "px", top: "0px", width: dw + "px", height: dh + "px" }, G);
  let screen;
  if (laptop) {
    const lw = 560, lh = 360, bez = 16;
    const lid = UI.el({ left: (dw - lw) / 2 + "px", top: "0px", width: lw + "px", height: lh + "px", borderRadius: T.r.lg + "px", background: T.surfaceSolid,
      border: `1px solid ${T.ink4}`, boxSizing: "border-box", boxShadow: T.shadow }, dev);
    screen = UI.el({ left: bez + "px", top: bez + "px", width: (lw - bez * 2 - 2) + "px", height: (lh - bez * 2 - 6) + "px", borderRadius: T.r.sm + "px",
      overflow: "hidden", background: "#000" }, lid);
    UI.el({ left: (lw / 2 - 4) + "px", top: "5px", width: "6px", height: "6px", borderRadius: "50%", background: T.ink4 }, lid);
    const base = UI.el({ left: "0px", top: (lh - 2) + "px", width: dw + "px", height: "22px", borderRadius: "0 0 14px 14px",
      background: `linear-gradient(${T.ink3}, ${T.surfaceSolid})`, boxShadow: T.shadowSoft }, dev);
    UI.el({ left: (dw / 2 - 60) + "px", top: "0px", width: "120px", height: "7px", borderRadius: "0 0 7px 7px", background: T.surfaceSolid }, base);
  } else {
    const bez = 12;
    const body = UI.el({ left: "0px", top: "0px", width: dw + "px", height: dh + "px", borderRadius: "52px", background: T.surfaceSolid,
      border: `2px solid ${T.ink4}`, boxSizing: "border-box", boxShadow: T.shadow }, dev);
    screen = UI.el({ left: bez + "px", top: bez + "px", width: (dw - bez * 2 - 4) + "px", height: (dh - bez * 2 - 4) + "px", borderRadius: "40px",
      overflow: "hidden", background: "#000" }, body);
    UI.el({ left: (dw / 2 - 48) + "px", top: (bez + 12) + "px", width: "96px", height: "28px", borderRadius: "14px", background: "#000" }, body);
  }
  const sw = parseFloat(screen.style.width), sh = parseFloat(screen.style.height);
  const src = (P.images || [])[0];
  const img = UI.el({ left: "0px", top: "0px", width: sw + "px", height: sh + "px", transformOrigin: "50% 30%" }, screen, "img");
  if (src) { img.src = src; img.style.objectFit = "cover"; img.style.objectPosition = "50% 0%"; }
  const glare = UI.el({ left: "0px", top: "0px", width: sw + "px", height: sh + "px",
    background: "linear-gradient(125deg, rgba(255,255,255,.10) 0%, rgba(255,255,255,0) 38%)" }, screen);

  let capEl = null;
  if (capH) {
    capEl = UI.el({ left: dx + "px", top: (dh + capGap) + "px", width: (laptop ? W : Math.max(dw, 420)) + "px", height: capH + "px" }, G);
    if (!laptop && right) capEl.style.left = (W - Math.max(dw, 420) - (W - dx - dw)) + "px";
    const cw = parseFloat(capEl.style.width), al = laptop ? "center" : right ? "right" : "left";
    let cy = 0;
    if (eyebrow) { UI.label(capEl, fit1(eyebrow.toUpperCase(), 18, UI.F.bold, cw, 0.14), 0, 0, { size: 18, color: T.accent, w: cw, align: al }); cy = 32; }
    if (caption) {
      const cs = UI.fitSize(caption, cw, 30, 20, UI.F.bold);
      UI.text(capEl, fit1(caption, cs, UI.F.bold, cw), { left: "0px", top: cy + "px", width: cw + "px", textAlign: al, fontSize: cs + "px", lineHeight: "40px",
        textShadow: "0 2px 12px rgba(0,0,0,.5)" });
    }
  }

  /* choreography: rise, screen wakes (dark -> picture), slow push, caption follows */
  tl.fromTo(dev, { opacity: 0, y: 40, scale: 0.97 }, { opacity: 1, y: 0, scale: 1, duration: 0.7, ease: "expo.out", immediateRender: false }, t.inAt);
  tl.set(dev, { opacity: 0 }, 0);
  tl.fromTo(img, { opacity: 0 }, { opacity: 1, duration: 0.45, ease: "power2.out", immediateRender: false }, t.inAt + 0.25);
  tl.set(img, { opacity: 0 }, 0);
  tl.fromTo(img, { scale: 1 }, { scale: 1.05, duration: Math.max(0.5, t.exitAt - t.inAt - 0.25), ease: "sine.inOut", immediateRender: false }, t.inAt + 0.25);
  tl.fromTo(glare, { opacity: 1 }, { opacity: 0.55, duration: 1.2, ease: "power2.out", immediateRender: false }, t.inAt + 0.3);
  if (capEl) UI.enter(tl, capEl, t.inAt + 0.3, "rise", { d: 0.5, dy: 10 });
  UI.drift(tl, dev, t.imp + 0.6, t.exitAt);
  [dev, capEl].filter(Boolean).forEach((e) => UI.leave(tl, e));
};
