/* sc_part_rewind: the "previously on" transition into a sequel. Spec: {from?, to?, cut?, span?}
   A VHS rewind: tape-tracking bands slide down the frame, a dark scan-line veil covers it, the
   old part's name ("TEIL 1") sits in a jittering "<<" badge with a timecode that runs backwards;
   at `cut` the frame is fully covered, the badge flips to the new part's name ("TEIL 2 >") with a
   short slam, then the veil lifts.  Transparent at the start and the end, fully covered at `cut`
   so the edit happens underneath.  Built for the 16:9 frame. */
SKINS.sc_part_rewind = (P, K, tl) => {
  const S = UI.spec, T = UI.T, d = P.duration;
  const mid = Math.min(Math.max(Number(S.cut) || d / 2, 0.2), d - 0.2);
  const from = String(S.from || "TEIL 1").toUpperCase(), to = String(S.to || "TEIL 2").toUpperCase();
  const root = UI.full().g;
  const veil = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", background: "#08090c", opacity: 0 }, root);
  UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: 0.35,
    background: "repeating-linear-gradient(0deg, rgba(255,255,255,.07) 0px, rgba(255,255,255,.07) 2px, transparent 2px, transparent 6px)" }, veil);
  /* tracking bands: bright strips that fall through the frame (fixed rows, no randomness) */
  const rows = [[90, 70], [310, 40], [470, 110], [690, 50], [860, 90]];
  const bands = rows.map(([y, h], i) => {
    const b = UI.el({ left: "0px", top: y + "px", width: "1920px", height: h + "px", opacity: 0,
      background: `linear-gradient(180deg, transparent, rgba(255,255,255,${0.16 + 0.03 * i}) 45%, rgba(255,255,255,.04) 80%, transparent)` }, root);
    return b;
  });
  const badge = UI.el({ left: "560px", top: "430px", width: "800px", height: "220px", opacity: 0, textAlign: "center" }, root);
  const rew = UI.text(badge, "◀◀ " + from, { left: "0px", top: "0px", width: "800px", textAlign: "center", fontSize: "120px",
    color: "#f4f4f6", letterSpacing: "0.06em", textShadow: "-7px 0 rgba(255,40,70,.75), 7px 0 rgba(40,200,255,.75)" });
  const tc = UI.text(badge, "00:00:00", { left: "0px", top: "150px", width: "800px", textAlign: "center", fontSize: "44px",
    color: T.accent, letterSpacing: "0.18em" });
  const fwd = UI.text(badge, to + " ▶", { left: "0px", top: "0px", width: "800px", textAlign: "center", fontSize: "120px",
    color: "#f4f4f6", letterSpacing: "0.06em", opacity: 0, textShadow: "-7px 0 rgba(255,40,70,.75), 7px 0 rgba(40,200,255,.75)" });
  const inD = Math.max(0.12, mid - 0.04), outD = Math.max(0.12, d - mid - 0.04);
  tl.set(veil, { opacity: 0 }, 0);
  tl.fromTo(veil, { opacity: 0 }, { opacity: 1, duration: inD, ease: "power2.in", immediateRender: false }, 0);
  tl.fromTo(veil, { opacity: 1 }, { opacity: 0, duration: outD, ease: "power2.out", immediateRender: false }, mid + 0.04);
  bands.forEach((b, i) => {
    const at = 0.03 * i;
    tl.set(b, { opacity: 1 }, at);
    tl.fromTo(b, { y: -240 }, { y: 1200, duration: Math.max(0.2, mid - at), ease: "none", immediateRender: false }, at);
    tl.set(b, { opacity: 0 }, mid);
    const at2 = mid + 0.02 * i;
    tl.set(b, { opacity: 1 }, at2);
    tl.fromTo(b, { y: -240 }, { y: 1200, duration: Math.max(0.2, d - at2 - 0.02), ease: "power1.out", immediateRender: false }, at2);
    tl.set(b, { opacity: 0 }, d - 0.02);
  });
  /* badge: jitter while rewinding, timecode counts backwards, flips to the new part at the cut */
  tl.set(badge, { opacity: 1 }, mid * 0.25);
  const steps = 8;
  for (let i = 0; i < steps; i++) tl.set(badge, { x: (i % 2 ? 1 : -1) * (6 + (i % 3) * 5) }, mid * 0.25 + (mid * 0.6 * i) / steps);
  const span = Number(S.span) > 0 ? Math.round(Number(S.span)) : 3725;
  const shown = { v: span };
  tl.fromTo(shown, { v: span }, { v: 0, duration: Math.max(0.2, mid * 0.75), ease: "power2.in", immediateRender: false, onUpdate: () => {
    const s = Math.round(shown.v), p = (n) => String(n).padStart(2, "0");
    tc.textContent = p(Math.floor(s / 3600)) + ":" + p(Math.floor((s % 3600) / 60)) + ":" + p(s % 60);
  } }, mid * 0.25);
  tl.set(rew, { opacity: 0 }, mid);
  tl.set(tc, { opacity: 0 }, mid);
  tl.set(badge, { x: 0 }, mid);
  tl.set(fwd, { opacity: 1 }, mid);
  tl.fromTo(fwd, { scale: 1.35 }, { scale: 1, duration: 0.28, ease: "expo.out", immediateRender: false }, mid);
  tl.to(badge, { opacity: 0, duration: Math.min(0.3, outD * 0.5), ease: "power2.in" }, Math.min(d - 0.15, mid + 0.4));
};
