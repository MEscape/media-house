/* sc_trans_liquid: transition (liquid flow). Spec: {cut?}
   A band of the deep ground with smooth wave edges (two slow sines, phase drifting) flows up through
   the frame: its top edge rises from below and the band covers everything at `cut` (default: the
   middle); then its bottom edge rises and uncovers the next shot.  A thin accent film runs ahead of
   the top edge and behind the bottom edge.  Transparent at start and end. */
SKINS.sc_trans_liquid = (P, K, tl) => {
  const S = UI.spec, T = UI.T, d = P.duration;
  const mid = Math.min(Math.max(Number(S.cut) || d / 2, 0.12), d - 0.12), end = d - 0.04;
  const root = UI.full().g;
  const sv = K.svgBox(1920, 1080, root, { left: "0px", top: "0px" });
  const film = K.svg("path", { fill: T.accent, d: "" }, sv.svg);
  const body = K.svg("path", { fill: "#121317", d: "" }, sv.svg);
  const A = 70, LOW = 1080 + 2 * A + 40, HIGH = -2 * A - 40;
  const wave = (x, ph, sgn) => A * Math.sin(x / 1920 * Math.PI * 2.1 + ph) * 0.65 + A * 0.35 * Math.sin(x / 1920 * Math.PI * 4.3 - ph * 1.7) * sgn;
  const band = (yt, yb, ph, grow) => {
    let top = "", bot = "";
    for (let x = 0; x <= 1920; x += 40) top += (x ? " L" : "M") + x + "," + (yt - grow + wave(x, ph, 1)).toFixed(1);
    for (let x = 1920; x >= 0; x -= 40) bot += " L" + x + "," + (yb + grow + wave(x, ph + 1.3, -1)).toFixed(1);
    return top + bot + " Z";
  };
  const st = { yt: LOW, yb: LOW, ph: 0 };
  const draw = () => {
    body.setAttribute("d", st.yt < st.yb ? band(st.yt, st.yb, st.ph, 0) : "");
    film.setAttribute("d", st.yt < st.yb ? band(st.yt, st.yb, st.ph + 0.25, 22) : "");
  };
  draw();
  tl.fromTo(st, { yt: LOW, yb: LOW + 400 }, { yt: HIGH, duration: mid, ease: "power3.in", immediateRender: false, onUpdate: draw }, 0);
  tl.fromTo(st, { yb: LOW + 30 }, { yb: HIGH - 30, duration: end - mid, ease: "power3.out", immediateRender: false, onUpdate: draw }, mid);
  tl.fromTo(st, { ph: 0 }, { ph: 2.2, duration: end, ease: "none", immediateRender: false, onUpdate: draw }, 0);
  tl.set(sv.box, { opacity: 0 }, end);
};
