/* sc_os_windows: generic desktop windows that stack up (invented neutral chrome, no OS look), full
   screen.  Spec: {windows: [{title, text?, progress?}], beats?}
   Each window lands on its beat in a cascade; the one before steps back (focus moves on).  A window
   with `progress` (0..100) fills its loading bar after it lands; text wraps to three lines.  The
   camera eases slowly toward the newest window.  1..6 windows. */
SKINS.sc_os_windows = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const wins = (Array.isArray(S.windows) ? S.windows : []).map((w) => (w && typeof w === "object" ? w : { title: w }))
    .filter((w) => w.title != null && String(w.title).trim()).slice(0, 6);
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

  const F = UI.full(), root = F.g;
  UI.ground(tl, root, { exit: t.ex });
  const cam = UI.el({ left: "0px", top: "0px", width: "1920px", height: "1080px", transformOrigin: "0 0" }, root);
  const n = Math.max(1, wins.length), WW = 880, barH = 58, pad = 40, dx = 72, dy = 64;
  /* every window gets the height of its own content */
  const lays = wins.map((w) => {
    const ls = w.text != null && String(w.text).trim() ? wrap(String(w.text).trim(), 32, UI.F.regular, WW - pad * 2, 3) : [];
    const pr = w.progress != null && isFinite(Number(w.progress)) ? Math.min(100, Math.max(0, Number(w.progress))) : null;
    const bodyH = (ls.length ? ls.length * 46 : 0) + (pr != null ? (ls.length ? 28 : 0) + 64 : 0);
    return { w, ls, pr, h: barH + pad + Math.max(bodyH, 46) + pad };
  });
  const spanW = WW + (n - 1) * dx, spanH = Math.max(...lays.map((o, i) => i * dy + o.h), 200);
  const x0 = (1920 - spanW) / 2, y0 = Math.max(70, (1080 - spanH) / 2);
  const els = lays.map((o, i) => {
    const x = x0 + i * dx, y = y0 + i * dy;
    const win = UI.el({ left: x + "px", top: y + "px", width: WW + "px", height: o.h + "px", borderRadius: T.r.lg + "px", background: L.card, overflow: "hidden",
      boxShadow: "0 40px 90px rgba(0,0,0,.45), 0 8px 24px rgba(0,0,0,.25)" }, cam);
    const bar = UI.el({ left: "0px", top: "0px", width: WW + "px", height: barH + "px", background: L.bg }, win);
    UI.el({ left: "0px", top: (barH - 1) + "px", width: WW + "px", height: "1px", background: L.line }, bar);
    [0, 1, 2].forEach((k) => UI.el({ left: (24 + k * 24) + "px", top: (barH / 2 - 7) + "px", width: "14px", height: "14px", borderRadius: "50%", background: L.ink3, opacity: 0.45 }, bar));
    const title = String(o.w.title).trim(), tw = WW - 120 - 40;
    const ts = UI.fitSize(title, tw, 24, 18, UI.F.bold);
    UI.text(bar, wrap(title, ts, UI.F.bold, tw, 1)[0], { left: "120px", top: "0px", lineHeight: barH + "px", fontSize: ts + "px", color: L.ink });
    let by = barH + pad;
    o.ls.forEach((l) => { UI.text(win, l, { left: pad + "px", top: by + "px", lineHeight: "46px", fontSize: "32px", fontFamily: UI.F.regular, color: L.ink }); by += 46; });
    let fill = null, pct = null;
    if (o.pr != null) {
      by += o.ls.length ? 28 : 0;
      const trW = WW - pad * 2 - 120;
      UI.el({ left: pad + "px", top: (by + 22) + "px", width: trW + "px", height: "16px", borderRadius: "8px", background: L.line, overflow: "hidden" }, win);
      fill = UI.el({ left: pad + "px", top: (by + 22) + "px", width: trW + "px", height: "16px", borderRadius: "8px", background: L.focus, transformOrigin: "0 50%", transform: "scaleX(0)" }, win);
      pct = UI.text(win, "0 %", { left: (WW - pad - 104) + "px", width: "104px", textAlign: "right", top: (by + 10) + "px", lineHeight: "40px",
        fontSize: "30px", color: L.ink, fontVariantNumeric: "tabular-nums" });
    }
    if (!o.ls.length && o.pr == null) {   // a bare window: neutral content lines, never invented text
      [[0, 420], [1, 560], [2, 300]].forEach(([k, w]) => UI.el({ left: pad + "px", top: (barH + pad + k * 26) + "px", width: w + "px", height: "12px", borderRadius: "6px", background: L.line }, win));
    }
    return { win, fill, pct, o, x, y };
  });

  /* choreography: cascade on the beats; focus steps forward; camera eases toward the newest */
  const bt = UI.beats(els.length, t.inAt + 0.1, t.exitAt - 1.0);
  for (let i = 1; i < bt.length; i++) bt[i] = Math.max(bt[i], bt[i - 1] + 0.25);
  els.forEach((e, i) => {
    tl.fromTo(e.win, { opacity: 0, y: 30, scale: 0.97 }, { opacity: 1, y: 0, scale: 1, duration: 0.55, ease: "expo.out", immediateRender: false }, bt[i]);
    tl.set(e.win, { opacity: 0 }, 0);
    if (i > 0) tl.to(els[i - 1].win, { filter: "brightness(.9)", duration: 0.4, ease: "power2.out" }, bt[i] + 0.05);
    if (e.fill) {
      const st = { v: 0 }, end = Math.min(bt[i + 1] != null ? bt[i + 1] - 0.1 : t.exitAt - 0.2, bt[i] + 1.6);
      const show = () => { e.fill.style.transform = `scaleX(${st.v / 100})`; e.pct.textContent = Math.round(st.v) + " %"; };
      tl.fromTo(st, { v: 0 }, { v: e.o.pr, duration: Math.max(0.3, end - bt[i] - 0.3), ease: "power2.inOut", immediateRender: false, onUpdate: show }, bt[i] + 0.3);
      tl.set(st, { v: 0, onComplete: show }, 0);
    }
  });
  const last = els[els.length - 1];
  if (last) {
    const fx = last.x + WW / 2, fy = last.y + last.o.h / 2, s = 1.04;
    tl.fromTo(cam, { scale: 1, x: 0, y: 0 }, { scale: s, x: (960 - fx) * 0.12 + 960 * (1 - s), y: (540 - fy) * 0.12 + 540 * (1 - s),
      duration: Math.max(0.5, t.exitAt - t.inAt + t.ex), ease: "sine.inOut", immediateRender: false }, t.inAt);
  }
  tl.to(cam, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
