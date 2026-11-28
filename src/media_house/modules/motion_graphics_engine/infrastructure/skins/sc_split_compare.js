/* sc_split_compare: two supplied pictures side by side, versus or before/after. Spec + 2 images:
   {left: {label, sub?, focus?: {x, y}}, right: {label, sub?, focus?: {x, y}}, mode?: "versus" | "before_after",
    eyebrow?, beats?}
   Two glass windows fill the scene, each picture cropped to fill (focus: the point of the picture
   to keep in view, 0-1).  Labels sit on a dark fade at each window's foot.  Between them: a "VS"
   disc (versus) or an arrow disc (before_after).  beats: the moments the speech names the left
   and the right side; the named side comes up, the other dims, both even out at the end. */
SKINS.sc_split_compare = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const clamp = (v, a, b) => Math.min(Math.max(v, a), b);
  const has = (v) => v != null && String(v).trim() !== "";
  const ell = (s, size, fam, w) => { let x = String(s); if (UI.measure(x, size, fam) <= w) return x; while (x.length > 1 && UI.measure(x + "…", size, fam) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; };
  const sides = [S.left, S.right].map((o) => (o && typeof o === "object" ? o : { label: o == null ? "" : String(o) }));
  const root = UI.full().g;
  UI.ground(tl, root, { exit: t.ex });
  const eyebrow = has(S.eyebrow) ? String(S.eyebrow).trim() : "";
  const X = 96, gap = 24, top = eyebrow ? 150 : 96, bottom = 984;
  const WW = (1920 - X * 2 - gap) / 2, WH = bottom - top;
  let eye = null;
  if (eyebrow) {
    const es = UI.fitSize(eyebrow.toUpperCase(), 1920 - X * 2 - 48, 24, 16, UI.F.bold, 0.14);
    eye = UI.label(root, eyebrow, X + 48, 88, { size: es, color: T.ink });
    const bar = UI.el({ left: X + "px", top: (88 + es * 0.6) + "px", width: "32px", height: "3px", background: T.accent }, root);
    eye = [bar, eye];
  }
  const wins = sides.map((sd, i) => {
    const x = X + i * (WW + gap);
    const w = UI.panel(root, x, top, WW, WH, { r: T.r.xl, clip: true });
    const img = UI.el({ left: "0px", top: "0px", width: WW + "px", height: WH + "px" }, w, "img");
    const f = sd.focus && typeof sd.focus === "object" ? sd.focus : {};
    img.style.objectFit = "cover";
    img.style.objectPosition = `${clamp(Number(f.x ?? 0.5), 0, 1) * 100}% ${clamp(Number(f.y ?? 0.5), 0, 1) * 100}%`;
    if ((P.images || [])[i]) img.src = P.images[i];
    const shade = UI.el({ left: "0px", top: "0px", width: WW + "px", height: WH + "px", background: "rgba(0,0,0,.5)", opacity: 0 }, w);
    UI.el({ left: "0px", top: (WH - 260) + "px", width: WW + "px", height: "260px", background: "linear-gradient(180deg, rgba(0,0,0,0), rgba(0,0,0,.78))" }, w);
    const inner = WW - 80, lt = String(sd.label || "").trim();
    const ls = UI.fitSize(lt, inner, 52, 30, UI.F.bold);
    const sub = has(sd.sub) ? String(sd.sub).trim() : "";
    const ss = sub ? UI.fitSize(sub, inner, 26, 18, UI.F.regular) : 0;
    const subH = sub ? Math.round(ss * 1.5) : 0;
    const lab = UI.text(w, ell(lt, ls, UI.F.bold, inner), { left: "40px", top: (WH - 40 - subH - Math.round(ls * 1.2)) + "px", fontSize: ls + "px", letterSpacing: "-0.01em" });
    const subEl = sub ? UI.text(w, ell(sub, ss, UI.F.regular, inner), { left: "40px", top: (WH - 40 - subH + 4) + "px", fontSize: ss + "px", fontFamily: UI.F.regular, color: T.ink2 }) : null;
    return { w, img, shade, lab, subEl, x };
  });
  /* the centre disc */
  const D = 104, disc = UI.el({ left: (960 - D / 2) + "px", top: (top + WH / 2 - D / 2) + "px", width: D + "px", height: D + "px", borderRadius: "50%",
    background: T.accent, boxShadow: `0 12px 30px rgba(0,0,0,.5), 0 0 0 8px ${T.surfaceSolid}` }, root);
  if (S.mode === "before_after") UI.icon(disc, "arrow", D / 2 - 24, D / 2 - 24, 48, "#111", 2.6);
  else UI.text(disc, "VS", { left: "0px", top: "0px", width: D + "px", height: D + "px", lineHeight: D + "px", textAlign: "center", fontSize: "36px", fontFamily: UI.F.black, color: "#111", letterSpacing: "0.02em" });

  /* choreography */
  if (eye) eye.forEach((e, i) => UI.enter(tl, e, t.inAt + i * 0.06, i ? "rise" : "mask", { d: 0.5, dy: 8 }));
  wins.forEach((v, i) => {
    UI.enter(tl, v.w, t.inAt + 0.05 + i * 0.1, "slide", { d: 0.7, dx: i ? 60 : -60 });
    tl.fromTo(v.img, { scale: 1.08 }, { scale: 1.0, duration: t.exitAt + t.ex - t.inAt, ease: "sine.out", immediateRender: true }, t.inAt);
    UI.enter(tl, v.lab, Math.max(t.inAt + 0.35, t.imp - 0.2) + i * 0.12, "maskUp", { d: 0.55 });
    if (v.subEl) UI.enter(tl, v.subEl, Math.max(t.inAt + 0.45, t.imp - 0.1) + i * 0.12, "rise", { d: 0.5, dy: 8 });
  });
  tl.set(disc, { opacity: 0 }, 0);
  tl.fromTo(disc, { opacity: 0, scale: 0.85 }, { opacity: 1, scale: 1, duration: 0.45, ease: "back.out(1.4)", immediateRender: false }, t.inAt + 0.35);
  if ((S.beats || []).length) {
    const bt = UI.beats(2, t.inAt + 0.6, t.exitAt - 0.8);
    [0, 1].forEach((k) => {
      const other = wins[1 - k];
      tl.to(other.shade, { opacity: 1, duration: 0.35, ease: "power2.out" }, bt[k]);
      tl.to(wins[k].shade, { opacity: 0, duration: 0.35, ease: "power2.out" }, bt[k]);
    });
    tl.to(wins.map((v) => v.shade), { opacity: 0, duration: 0.4, ease: "power2.inOut" }, Math.max(bt[1] + 0.9, t.exitAt - 0.6));
  }
  wins.forEach((v) => UI.leave(tl, v.w));
  UI.leave(tl, disc, { dy: 0 });
  if (eye) eye.forEach((e) => UI.leave(tl, e));
};
