/* sc_polaroid: a supplied photo as an instant print beside the speaker. Spec + 1 image:
   {caption, sub?, credit?, beats?}
   A white print (even border, wider bottom strip) with a strip of clear tape, a soft shadow and a
   slight tilt toward the speaker.  It drops in and settles, the photo "develops" from pale to full
   colour, the caption sets on the strip on the impact, an optional credit sits under the print.
   The print floats a few px during the hold. */
SKINS.sc_polaroid = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const has = (v) => v != null && String(v).trim() !== "";
  const ell = (s, size, fam, w) => { let x = String(s); if (UI.measure(x, size, fam) <= w) return x; while (x.length > 1 && UI.measure(x + "…", size, fam) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; };
  const W = 520, PW = 440, border = 22, photo = PW - border * 2;
  const strip = has(S.sub) ? 124 : 96, PH = border + photo + strip;
  const credH = has(S.credit) ? 52 : 0, H = PH + 40 + credH;
  const R = UI.room(W, H), G = R.g;
  const tilt = P.side === "left" ? 2.5 : -2.5;

  const print = UI.el({ left: (W - PW) / 2 + "px", top: "24px", width: PW + "px", height: PH + "px", background: L.card, borderRadius: "4px",
    boxShadow: "0 22px 44px rgba(0,0,0,.45), 0 3px 8px rgba(0,0,0,.30)", transformOrigin: "50% 40%" }, G);
  const frame = UI.el({ left: border + "px", top: border + "px", width: photo + "px", height: photo + "px", background: T.surfaceSolid, overflow: "hidden", borderRadius: "2px" }, print);
  const img = UI.el({ left: "0px", top: "0px", width: photo + "px", height: photo + "px" }, frame, "img");
  img.style.objectFit = "cover";
  if ((P.images || [])[0]) img.src = P.images[0];
  /* faint inner shade so the photo sits in the paper, not on it */
  UI.el({ left: "0px", top: "0px", width: photo + "px", height: photo + "px", boxShadow: "inset 0 0 0 1px rgba(0,0,0,.12), inset 0 0 18px rgba(0,0,0,.18)" }, frame);
  const inner = PW - border * 2;
  const cap = String(S.caption || "").trim();
  const cs = UI.fitSize(cap, inner, 34, 22, UI.F.bold);
  const capEl = UI.text(print, ell(cap, cs, UI.F.bold, inner), { left: border + "px", top: (border + photo + 22) + "px", width: inner + "px", fontSize: cs + "px",
    color: L.ink, letterSpacing: "-0.01em", lineHeight: Math.round(cs * 1.2) + "px" });
  let subEl = null;
  if (has(S.sub)) {
    const ss = UI.fitSize(String(S.sub), inner, 22, 16, UI.F.regular);
    subEl = UI.text(print, ell(String(S.sub).trim(), ss, UI.F.regular, inner), { left: border + "px", top: (border + photo + 22 + Math.round(cs * 1.2) + 8) + "px",
      width: inner + "px", fontSize: ss + "px", fontFamily: UI.F.regular, color: L.ink2 });
  }
  /* clear tape: precise edges, slightly frosted */
  const tape = UI.el({ left: (PW / 2 - 78) + "px", top: "-20px", width: "156px", height: "42px", background: "rgba(255,255,255,.55)",
    boxShadow: "0 2px 6px rgba(0,0,0,.18), inset 0 0 0 1px rgba(255,255,255,.35)", transform: `rotate(${-tilt * 1.4}deg)`, backdropFilter: "blur(1px)" }, print);
  let cred = null;
  if (credH) {
    const ct = String(S.credit).trim(), size = UI.fitSize(ct, W - 40, 18, 13, UI.F.regular);
    cred = UI.text(G, ell(ct, size, UI.F.regular, W - 40), { left: "20px", top: (24 + PH + 34) + "px", width: (W - 40) + "px", textAlign: "center", fontSize: size + "px",
      fontFamily: UI.F.regular, color: T.ink2, textShadow: "0 1px 10px rgba(0,0,0,.6)" });
  }

  /* choreography */
  tl.set(print, { opacity: 0, y: -36, rotation: tilt - 7, scale: 1.04 }, 0);
  tl.to(print, { opacity: 1, duration: 0.25, ease: "power2.out" }, t.inAt);
  tl.to(print, { y: 0, rotation: tilt, scale: 1, duration: 0.75, ease: "expo.out" }, t.inAt);
  tl.fromTo(img, { filter: "brightness(1.55) saturate(0.1) contrast(.8)" }, { filter: "brightness(1) saturate(1) contrast(1)", duration: 1.4, ease: "power2.out", immediateRender: true }, t.inAt + 0.15);
  tl.fromTo(tape, { opacity: 0, scaleX: 0.7 }, { opacity: 1, scaleX: 1, duration: 0.35, ease: "expo.out", immediateRender: false }, t.inAt + 0.35);
  tl.set(tape, { opacity: 0 }, 0);
  UI.enter(tl, capEl, Math.max(t.inAt + 0.3, t.imp - 0.2), "mask", { d: 0.55 });
  if (subEl) UI.enter(tl, subEl, Math.max(t.inAt + 0.4, t.imp), "rise", { d: 0.5, dy: 8 });
  if (cred) UI.enter(tl, cred, t.imp + 0.25, "rise", { d: 0.5, dy: 8 });
  const f0 = t.inAt + 0.9;
  if (t.exitAt - f0 > 0.8) tl.to(print, { y: -5, rotation: tilt * 0.8, duration: t.exitAt - f0, ease: "sine.inOut" }, f0);
  UI.leave(tl, print, { dy: -14 });
  if (cred) UI.leave(tl, cred);
};
