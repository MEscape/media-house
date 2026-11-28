/* sc_headline_cutout: a news screenshot's headline cut out and enlarged, with its source.
   Spec + 1 image (the screenshot): {box: {x, y, w, h}, source, date?, mark?, beats?}
   box: the headline as a share (0-1) of the screenshot.  The page shows first as a small card
   (scrolled to the headline, which an accent frame marks), then the headline lifts off the page
   as a paper cut-out (white edge, soft shadow, slight tilt) and grows to the full width in front
   of it; the page dims.  An accent highlighter sweeps over the cut-out (mark: false skips it) and
   the source line sets below.  The screenshot's size is read when it has loaded. */
SKINS.sc_headline_cutout = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.35);
  const clamp = (v, a, b) => Math.min(Math.max(v, a), b);
  const num = (v, d) => { const n = Number(v); return isFinite(n) ? n : d; };
  const has = (v) => v != null && String(v).trim() !== "";
  const ell = (s, size, fam, w) => { let x = String(s); if (UI.measure(x, size, fam) <= w) return x; while (x.length > 1 && UI.measure(x + "…", size, fam) > w) x = x.slice(0, -1); return x.trimEnd() + "…"; };
  const b0 = S.box && typeof S.box === "object" ? S.box : {};
  const bx = clamp(num(b0.x, 0), 0, 0.98), by = clamp(num(b0.y, 0), 0, 0.98);
  const box = { x: bx, y: by, w: clamp(num(b0.w, 1), 0.02, 1 - bx), h: clamp(num(b0.h, 0.1), 0.01, 1 - by) };
  const src = (P.images || [])[0] || "";
  const W = 600, CW = 520, CH = 300, cx0 = (W - CW) / 2, FW = 580, edge = 10, cutTop = 196, srcH = 76;
  const H = cutTop + 280 + 24 + srcH;
  const R = UI.room(W, H, null, "top"), G = R.g;

  /* the page card */
  const card = UI.el({ left: cx0 + "px", top: "0px", width: CW + "px", height: CH + "px", borderRadius: T.r.md + "px", overflow: "hidden",
    background: L.card, boxShadow: T.shadow }, G);
  const page = UI.el({ left: "0px", top: "0px", transformOrigin: "0 0" }, card, "img");
  const mark = UI.el({ left: "0px", top: "0px", width: "10px", height: "10px", borderRadius: "4px", border: `2px solid ${T.accent}`, boxShadow: `0 0 0 3px ${T.accent}33`, boxSizing: "border-box" }, card);
  const dim = UI.el({ left: "0px", top: "0px", width: CW + "px", height: CH + "px", background: "rgba(0,0,0,.55)" }, card);
  /* the cut-out: white paper edge around a window onto the headline */
  const hold = UI.el({ left: "0px", top: "0px", width: W + "px", height: H + "px" }, G);   // leaves; the cut-out's own transform is the lift
  const cut = UI.el({ left: "0px", top: "0px", width: (FW + edge * 2) + "px", height: "100px", background: L.card, borderRadius: "3px",
    boxShadow: "0 24px 48px rgba(0,0,0,.5), 0 3px 8px rgba(0,0,0,.3)", transformOrigin: "0 0" }, hold);
  const win = UI.el({ left: edge + "px", top: edge + "px", width: FW + "px", height: "80px", overflow: "hidden" }, cut);
  const crop = UI.el({ left: "0px", top: "0px", transformOrigin: "0 0" }, win, "img");
  const hl = S.mark === false ? null : UI.el({ left: "0px", top: "0px", width: FW + "px", height: "80px", background: T.accent, opacity: 0.55,
    mixBlendMode: "multiply", transformOrigin: "0 50%" }, win);
  /* source line */
  const sp = UI.panel(G, 0, cutTop + 200, W, srcH, { r: T.r.lg });
  const lab = UI.label(sp, "Quelle", 24, 14, { size: 15, color: T.ink3 });
  const date = has(S.date) ? String(S.date).trim() : "";
  const dW = date ? Math.ceil(UI.measure(date, 20, UI.F.regular)) + 24 : 0;
  const st = String(S.source || "").trim(), ss = UI.fitSize(st, W - 48 - dW, 24, 16, UI.F.bold);
  const srcEl = UI.text(sp, ell(st, ss, UI.F.bold, W - 48 - dW), { left: "24px", top: "36px", fontSize: ss + "px", lineHeight: "28px" });
  const dateEl = date ? UI.text(sp, date, { left: (W - 24 - dW + 24) + "px", top: "38px", fontSize: "20px", fontFamily: UI.F.regular, color: T.ink2 }) : null;

  /* geometry, once the screenshot's size is known */
  const lift = { p: 0 };
  let geo = null;
  const layout = (pw, ph) => {
    const bw = box.w * pw, bh = box.h * ph;
    const ch = clamp(FW * bh / bw, 48, 280), s = Math.min(FW / bw, ch / bh);
    /* page view: page width = card width, scrolled so the headline sits at 40 % of the card */
    const ps = CW / pw, py = clamp(CH * 0.4 - (box.y + box.h / 2) * ph * ps, CH - ph * ps, 0);
    Object.assign(page.style, { width: pw + "px", height: ph + "px", transform: `translate(0px, ${py}px) scale(${ps})` });
    const mr = { x: box.x * pw * ps - 6, y: py + box.y * ph * ps - 6, w: bw * ps + 12, h: bh * ps + 12 };
    Object.assign(mark.style, { left: mr.x + "px", top: mr.y + "px", width: mr.w + "px", height: mr.h + "px" });
    Object.assign(crop.style, { width: pw + "px", height: ph + "px", transform: `translate(${(FW - bw * s) / 2 - box.x * pw * s}px, ${(ch - bh * s) / 2 - box.y * ph * s}px) scale(${s})` });
    win.style.height = ch + "px"; cut.style.height = (ch + edge * 2) + "px";
    if (hl) Object.assign(hl.style, { top: Math.round(ch * 0.12) + "px", height: Math.round(ch * 0.76) + "px" });
    const fy = Math.min(cutTop, CH - 40 - (ch + edge * 2) / 2);
    sp.style.top = (fy + ch + edge * 2 + 24) + "px";
    /* the cut-out starts exactly over the marked headline on the page */
    const fs = bw * ps / FW, from = { x: cx0 + box.x * pw * ps - edge * fs, y: py + box.y * ph * ps - edge * fs, s: fs };
    geo = { from, to: { x: (W - FW - edge * 2) / 2, y: fy, s: 1 } };
    render();
  };
  const render = () => {
    if (!geo) return;
    const p = lift.p, a = geo.from, b = geo.to;
    cut.style.transform = `translate(${a.x + (b.x - a.x) * p}px, ${a.y + (b.y - a.y) * p}px) scale(${a.s + (b.s - a.s) * p}) rotate(${-1.4 * p}deg)`;
  };
  page.onload = () => layout(page.naturalWidth, page.naturalHeight);
  if (src) { page.src = src; crop.src = src; }
  if (!src) layout(1440, 2000);

  /* choreography */
  const tLift = Math.max(t.inAt + 0.9, t.imp - 0.1);
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6, dy: 20 });
  tl.set(mark, { opacity: 0 }, 0);
  tl.fromTo(mark, { opacity: 0, scale: 1.08 }, { opacity: 1, scale: 1, duration: 0.4, ease: "expo.out", immediateRender: false }, t.inAt + 0.4);
  tl.set(dim, { opacity: 0 }, 0);
  tl.to(dim, { opacity: 1, duration: 0.5, ease: "power2.out" }, tLift);
  tl.to(mark, { opacity: 0, duration: 0.2 }, tLift);
  tl.set(cut, { opacity: 0 }, 0);
  tl.set(cut, { opacity: 1 }, tLift);
  tl.fromTo(lift, { p: 0 }, { p: 1, duration: 0.8, ease: "expo.inOut", immediateRender: false, onUpdate: render }, tLift);
  if (hl) {
    const at = UI.beats(1, tLift + 0.85, t.exitAt - 0.6)[0];
    tl.set(hl, { scaleX: 0 }, 0);
    tl.to(hl, { scaleX: 1, duration: 0.55, ease: "power2.inOut" }, at);
  }
  UI.enter(tl, sp, tLift + 0.55, "rise", { d: 0.5, dy: 12 });
  [lab, srcEl, dateEl].filter(Boolean).forEach((e, i) => UI.enter(tl, e, tLift + 0.65 + i * 0.06, "rise", { d: 0.45, dy: 6 }));
  UI.leave(tl, card); UI.leave(tl, hold, { dy: -14 }); UI.leave(tl, sp);
};
