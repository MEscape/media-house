/* sc_toggle_switch: a switch that flips between two named states (two-state contrast).
   Spec: {off, on, label?, start?: "on", beats?}
   The switch sits left, the two states stack on the right; the active state is set bold in ink with
   an accent marker, the other recedes.  It flips on every beat (default once, on the impact):
   the knob glides across, the track takes the accent when on.  States wrap to two lines. */
SKINS.sc_toggle_switch = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const offT = String(S.off == null ? "" : S.off).trim(), onT = String(S.on == null ? "" : S.on).trim();
  const label = S.label != null ? String(S.label).trim() : "";
  const startOn = String(S.start || "").trim().toLowerCase() === "on";
  const wrap = (s, size, fam, w, max) => {
    const out = []; let cur = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = cur ? cur + " " + wd : wd;
      if (cur && UI.measure(nx, size, fam) > w) { out.push(cur); cur = wd; } else cur = nx;
    }
    if (cur) out.push(cur);
    const cut = out.length > max; out.length = Math.min(out.length, max);
    return out.map((l, i) => { let x = l + (cut && i === out.length - 1 ? "…" : "");
      while (x.length > 1 && UI.measure(x, size, fam) > w) x = x.slice(0, -2) + "…"; return x; });
  };

  const W = 560, pad = 32, swW = 132, swH = 72, kn = 58;
  const tx = pad + swW + 32, tw = W - tx - pad, fs = 28, lh = 36;
  const offL = wrap(offT, fs, UI.F.bold, tw - 24, 2), onL = wrap(onT, fs, UI.F.bold, tw - 24, 2);
  const labH = label ? 44 : 0;
  const blockH = offL.length * lh + 20 + onL.length * lh;
  const bodyH = Math.max(swH, blockH);
  const H = pad + labH + bodyH + pad;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H, { r: T.r.xl });
  let labEl = null;
  if (label) labEl = UI.label(card, wrap(label.toUpperCase(), 19, UI.F.bold, W - pad * 2, 1)[0], pad, pad, { size: 19, color: T.ink2 });
  const by = pad + labH;
  const sy = by + (bodyH - swH) / 2;
  const track = UI.el({ left: pad + "px", top: sy + "px", width: swW + "px", height: swH + "px", borderRadius: swH / 2 + "px", background: T.raised,
    border: `1px solid ${T.line}`, boxSizing: "border-box" }, card);
  const lit = UI.el({ left: "0px", top: "0px", width: (swW - 2) + "px", height: (swH - 2) + "px", borderRadius: swH / 2 + "px", background: T.accent, opacity: startOn ? 1 : 0 }, track);
  const k0 = (swH - 2 - kn) / 2, k1 = swW - 2 - kn - k0;
  const knob = UI.el({ left: k0 + "px", top: k0 + "px", width: kn + "px", height: kn + "px", borderRadius: "50%", background: T.ink,
    boxShadow: "0 4px 10px rgba(0,0,0,.35)" }, track);
  /* the two states */
  const ty = by + (bodyH - blockH) / 2;
  const state = (ls, y0) => {
    const g = UI.el({ left: tx + "px", top: y0 + "px", width: tw + "px", height: (ls.length * lh) + "px" }, card);
    const mark = UI.el({ left: "0px", top: (lh / 2 - 5) + "px", width: "10px", height: "10px", borderRadius: "50%", background: T.accent }, g);
    const txt = ls.map((l, i) => UI.text(g, l, { left: "24px", top: (i * lh) + "px", lineHeight: lh + "px", fontSize: fs + "px" }));
    return { g, mark, txt };
  };
  const sOff = state(offL, ty), sOn = state(onL, ty + offL.length * lh + 20);
  const look = (s, active, at, d) => {
    s.txt.forEach((e) => tl.to(e, { color: active ? T.ink : T.ink3, duration: d, ease: "power2.out" }, at));
    tl.to(s.mark, { opacity: active ? 1 : 0, scale: active ? 1 : 0.4, duration: d, ease: "power2.out" }, at);
  };
  /* initial looks */
  [[sOff, !startOn], [sOn, startOn]].forEach(([s, a]) => { s.txt.forEach((e) => { e.style.color = a ? T.ink : T.ink3; }); s.mark.style.opacity = a ? 1 : 0; });
  knob.style.transform = `translateX(${startOn ? k1 - k0 : 0}px)`;

  /* choreography: card rises; on each beat the switch flips */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6, dy: 18 });
  if (labEl) UI.enter(tl, labEl, t.inAt + 0.1, "mask", { d: 0.5 });
  UI.enter(tl, sOff.g, t.inAt + 0.15, "rise", { d: 0.5, dy: 8 });
  UI.enter(tl, sOn.g, t.inAt + 0.22, "rise", { d: 0.5, dy: 8 });
  const nb = Math.max(1, (S.beats || []).filter((x) => isFinite(Number(x))).length);
  const bt = UI.beats(nb, Math.max(t.inAt + 0.6, t.imp), t.exitAt - 0.6);
  let on = startOn;
  bt.forEach((at) => {
    on = !on;
    tl.to(knob, { x: on ? k1 - k0 : 0, duration: 0.42, ease: "power3.inOut" }, at);
    tl.to(lit, { opacity: on ? 1 : 0, duration: 0.3, ease: "power2.out" }, at + 0.08);
    look(sOn, on, at + 0.12, 0.35); look(sOff, !on, at + 0.12, 0.35);
  });
  UI.drift(tl, G, t.imp + 0.5, t.exitAt);
  UI.leave(tl, card);
};
