/* sc_trans_radial: transition (radial sweep; the tasteful form of the star/spiral wipe). Spec: {cut?}
   A clock hand in the accent sweeps once around the centre and the deep ground follows it until
   the frame is covered at `cut` (default: the middle); on its second turn the hand uncovers the
   next shot.  A thin centre hub and a faint dial ring keep it designed, not novelty.
   Transparent at start and end. */
SKINS.sc_trans_radial = (P, K, tl) => {
  const S = UI.spec, T = UI.T, d = P.duration;
  const mid = Math.min(Math.max(Number(S.cut) || d / 2, 0.12), d - 0.12), end = d - 0.04;
  const root = UI.full().g;
  const slab = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px",
    background: "radial-gradient(ellipse at 50% 50%, #23252B 0, #15161A 55%, #0B0C0E 100%)", opacity: 0 }, root);
  UI.el({ left: "660px", top: "240px", width: "600px", height: "600px", boxSizing: "border-box", borderRadius: "50%",
    border: `2px solid ${T.line}` }, slab);
  const hand = UI.el({ left: "960px", top: "538px", width: "1200px", height: "4px", background: T.accent, transformOrigin: "0 50%",
    borderRadius: "2px", boxShadow: "0 0 18px rgba(0,0,0,.45)", opacity: 0 }, root);
  const hub = UI.el({ left: "948px", top: "528px", width: "24px", height: "24px", borderRadius: "50%", background: T.accent, opacity: 0 }, root);
  /* covered sector: [from, to] in degrees clockwise from 12 o'clock */
  const st = { a: 0, b: 0 };
  const draw = () => {
    const a = st.a, b = st.b, f = 0.4;                                  // f: soft edge (deg) against aliasing
    const head = a <= 0 ? "#000 0deg" : `transparent 0deg, transparent ${a}deg, #000 ${a + f}deg`;
    const tail = b >= 360 ? "#000 360deg" : `#000 ${b}deg, transparent ${b + f}deg, transparent 360deg`;
    const m = `conic-gradient(from 0deg at 50% 50%, ${head}, ${tail})`;
    slab.style.webkitMaskImage = m; slab.style.maskImage = m;
    hand.style.transform = `rotate(${(st.a > 0 ? st.a : st.b) - 90}deg)`;
  };
  draw();
  tl.set(slab, { opacity: 1 }, 0);
  tl.fromTo([hand, hub], { opacity: 0 }, { opacity: 1, duration: 0.06, ease: "none", immediateRender: false }, 0);
  tl.to([hand, hub], { opacity: 0, duration: 0.06, ease: "none" }, end - 0.06);
  tl.fromTo(st, { a: 0, b: 0 }, { b: 360.5, duration: mid, ease: "power2.in", immediateRender: false, onUpdate: draw }, 0);
  tl.fromTo(st, { a: 0, b: 360.5 }, { a: 360.5, duration: end - mid, ease: "power2.out", immediateRender: false, onUpdate: draw }, mid);
  tl.set([slab, hand, hub], { opacity: 0 }, end);
};
