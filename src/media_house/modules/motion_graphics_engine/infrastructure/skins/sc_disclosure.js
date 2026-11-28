/* sc_disclosure: a persistent disclosure label in a corner over the footage. Spec:
   {text, sub?, corner?: tl|tr|bl|br}
   A small dark-glass label: an accent tick, the label in tracked capitals, an optional quiet
   second line (each wraps to two lines before an ellipsis).  It slides in from its edge, stays still (it must stay readable, so no drift) and
   fades out at the exit.  No ground; the rest of the frame stays transparent. */
SKINS.sc_disclosure = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const corner = ["tl", "tr", "bl", "br"].includes(S.corner) ? S.corner : "tl";
  const right = corner[1] === "r", bottom = corner[0] === "b";
  const clip = (s, size, fam, w, track) => { s = String(s); if (UI.measure(s, size, fam, track) <= w) return s; while (s.length > 1 && UI.measure(s + "…", size, fam, track) > w) s = s.slice(0, -1); return s.trimEnd() + "…"; };
  const text = String(S.text == null ? "" : S.text).trim().toUpperCase(), sub = S.sub == null ? "" : String(S.sub).trim();
  /* at most two lines per text (a legal label stays readable: wrap before shrinking), last ellipsized */
  const lines2 = (str, size, fam, w, track) => {
    const out = []; let cur = "";
    for (const wd of str.split(/\s+/).filter(Boolean)) { const nx = cur ? cur + " " + wd : wd; if (cur && UI.measure(nx, size, fam, track) > w) { out.push(cur); cur = wd; } else cur = nx; }
    if (cur) out.push(cur);
    return out.length > 2 ? [out[0], clip(out.slice(1).join(" "), size, fam, w, track)] : out.map((l) => clip(l, size, fam, w, track));
  };
  const MAXW = 720, padL = 44, padR = 24, inW = MAXW - padL - padR;
  const tSize = 22, sSize = 18, tLh = 28, sLh = 24;
  const tL = lines2(text, tSize, UI.F.bold, inW, 0.14), sL = sub ? lines2(sub, sSize, UI.F.regular, inW, 0) : [];
  const inner = Math.max(...tL.map((l) => UI.measure(l, tSize, UI.F.bold, 0.14)), ...sL.map((l) => UI.measure(l, sSize, UI.F.regular)));
  const w = Math.ceil(Math.min(MAXW, padL + inner + padR));
  const txtH = tL.length * tLh + (sL.length ? 4 + sL.length * sLh : 0), h = Math.max(52, txtH + 24);
  const MX = 72, MY = 56;
  const root = UI.full().g;
  const x = right ? 1920 - MX - w : MX, y = bottom ? 1080 - MY - h : MY;
  const box = UI.panel(root, x, y, w, h, { r: T.r.md, bg: "rgba(16,17,20,.80)", shadow: T.shadowSoft });
  const tickH = Math.min(h - 24, Math.max(20, txtH - 8));
  const tick = UI.el({ left: "20px", top: Math.round((h - tickH) / 2) + "px", width: "4px", height: tickH + "px", borderRadius: "2px",
    background: T.accent, transformOrigin: "50% 0" }, box);
  const ty = Math.round((h - txtH) / 2);
  tL.forEach((l, i) => UI.text(box, l, { left: padL + "px", top: (ty + i * tLh) + "px", fontSize: tSize + "px", lineHeight: tLh + "px", letterSpacing: "0.14em", color: T.ink }));
  sL.forEach((l, i) => UI.text(box, l, { left: padL + "px", top: (ty + tL.length * tLh + 4 + i * sLh) + "px", fontSize: sSize + "px", lineHeight: sLh + "px",
    fontFamily: UI.F.regular, color: T.ink2 }));
  UI.enter(tl, box, t.inAt, "slide", { dx: right ? 28 : -28, d: 0.5 });
  tl.fromTo(tick, { scaleY: 0 }, { scaleY: 1, duration: 0.45, ease: "expo.out", immediateRender: false }, t.inAt + 0.12);
  tl.to(box, { opacity: 0, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
