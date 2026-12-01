/* sc_wipe_slab: the Shorts' scene change. Spec: {cut?, direction?: left|right}
   A yellow slanted slab sweeps across the tall frame, a dark one follows right behind; the frame is
   fully covered at `cut` (default the middle) where the next scene starts, then both leave the other
   way.  Transparent at the start and the end.  Built for 9:16 (UI.full() would only cover a 16:9 band). */
SKINS.sc_wipe_slab = (P, K, tl) => {
  const C = P.colors, S = (P.content && P.content.scene) || {}, d = P.duration;
  const mid = Math.min(Math.max(Number(S.cut) || d / 2, 0.1), d - 0.12), sgn = S.direction === "left" ? -1 : 1;
  [[C.yellow, 0], ["#14141c", 0.05]].forEach(([fill, lag]) => {
    const slab = K.div({ left: "-30%", top: "-10%", width: "160%", height: "120%", background: fill, transform: "skewX(" + (-14 * sgn) + "deg)", opacity: 0 });
    gsap.set(slab, { xPercent: -110 * sgn });
    tl.set(slab, { opacity: 1 }, 0);
    tl.fromTo(slab, { xPercent: -110 * sgn }, { xPercent: 0, duration: Math.max(0.08, mid - lag), ease: "power3.in", immediateRender: false }, lag);
    tl.fromTo(slab, { xPercent: 0 }, { xPercent: 110 * sgn, duration: Math.max(0.08, d - mid - 0.04), ease: "power3.out", immediateRender: false }, mid + lag);
    tl.set(slab, { opacity: 0 }, d - 0.02);
  });
};
