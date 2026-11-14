/* sc_stamp: a rule stated once, stamped. Spec: {text, sub?, beats?}
   A double-ruled seal in the accent (tilted 2.5 deg) lands with the one allowed punch exactly on the
   spoken word; a single hairline echo leaves the frame of the seal.  sub sits quietly below. */
SKINS.sc_stamp = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.32);
  const text = String(S.text == null ? "" : S.text).trim().toUpperCase();
  const sub = S.sub != null ? String(S.sub).trim() : "";
  const W = 560, pad = 32, inner = W - pad * 2, bx = 30, by = 26, tw = inner - bx * 2, sp = 0.03;

  const wrap = (s, size, fam, w, spc) => {
    const out = []; let cur = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = cur ? cur + " " + wd : wd;
      if (cur && UI.measure(nx, size, fam, spc) > w) { out.push(cur); cur = wd; } else cur = nx;
    }
    if (cur) out.push(cur);
    return out.length ? out : [""];
  };
  /* one line when it can be set large, else two balanced lines, else a greedy wrap */
  let size = UI.fitSize(text, tw, text.length <= 8 ? 72 : 60, 30, UI.F.black, sp), lines = [text];
  const words = text.split(/\s+/).filter(Boolean);
  if (size < 46 && words.length > 1) {
    let best = null;
    for (let k = 1; k < words.length; k++) {
      const a = words.slice(0, k).join(" "), b = words.slice(k).join(" ");
      const sz = Math.min(UI.fitSize(a, tw, 56, 26, UI.F.black, sp), UI.fitSize(b, tw, 56, 26, UI.F.black, sp));
      const bal = Math.abs(UI.measure(a, 40, UI.F.black) - UI.measure(b, 40, UI.F.black));
      if (!best || sz > best.sz || (sz === best.sz && bal < best.bal)) best = { sz, bal, lines: [a, b] };
    }
    if (best.sz > size) { size = best.sz; lines = best.lines; }
  }
  if (lines.some((l) => UI.measure(l, size, UI.F.black, sp) > tw)) lines = wrap(text, size, UI.F.black, tw, sp).slice(0, 3);
  const lh = Math.round(size * 1.08), stampH = lines.length * lh + by * 2;
  const subSize = sub ? UI.fitSize(sub, inner, 24, 18, UI.F.regular) : 0;
  const subLines = sub ? (UI.measure(sub, subSize, UI.F.regular) > inner ? wrap(sub, subSize, UI.F.regular, inner).slice(0, 2) : [sub]) : [];
  const subLh = Math.round(subSize * 1.35);
  const H = pad + stampH + (subLines.length ? 26 + 1 + 18 + subLines.length * subLh : 0) + pad;

  /* the seal hugs its text (min 300), the card hugs seal and sub, at the outer edge of the design box */
  const textW = Math.max(...lines.map((l) => UI.measure(l, size, UI.F.black, sp)));
  const subW = subLines.length ? Math.max(...subLines.map((l) => UI.measure(l, subSize, UI.F.regular))) : 0;
  const sw = Math.round(Math.min(inner, Math.max(300, textW + bx * 2 + 8, subW)));
  const cw = sw + pad * 2;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, P.side === "left" ? 0 : W - cw, 0, cw, H);
  const seal = UI.el({ left: pad + "px", top: pad + "px", width: sw + "px", height: stampH + "px" }, card);
  UI.el({ left: "0px", top: "0px", width: sw + "px", height: stampH + "px", boxSizing: "border-box", borderRadius: T.r.md + "px",
    border: `3px solid ${T.accent}`, background: "rgba(244,222,25,.05)" }, seal);
  UI.el({ left: "7px", top: "7px", width: (sw - 14) + "px", height: (stampH - 14) + "px", boxSizing: "border-box", borderRadius: (T.r.md - 4) + "px",
    border: `1px solid ${T.accent}`, opacity: 0.55 }, seal);
  lines.forEach((s, i) => UI.text(seal, s, { left: "0px", width: sw + "px", textAlign: "center", top: (by + i * lh) + "px",
    height: lh + "px", lineHeight: lh + "px", fontSize: size + "px", fontFamily: UI.F.black, letterSpacing: sp + "em", color: T.accent }));
  gsap.set(seal, { rotation: -2.5, transformOrigin: "50% 50%" });
  const echo = UI.el({ left: pad + "px", top: pad + "px", width: sw + "px", height: stampH + "px", boxSizing: "border-box",
    borderRadius: T.r.md + "px", border: `2px solid ${T.accent}`, opacity: 0 }, card);
  gsap.set(echo, { rotation: -2.5, transformOrigin: "50% 50%" });

  let rule = null, subEls = [];
  if (subLines.length) {
    const ry = pad + stampH + 26;
    rule = UI.hairline(card, pad, ry, sw);
    subEls = subLines.map((s, i) => UI.text(card, s, { left: pad + "px", width: sw + "px", textAlign: "center", top: (ry + 18 + i * subLh) + "px",
      fontSize: subSize + "px", lineHeight: subLh + "px", fontFamily: UI.F.regular, color: T.ink2, fontVariantNumeric: "tabular-nums" }));
  }

  /* choreography: the ground rises, the seal is stamped on the word, the echo leaves, sub follows */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.5 });
  const hit = UI.beats(1, Math.max(t.inAt + 0.3, t.imp), t.exitAt - 0.6)[0];
  UI.punch(tl, seal, hit - 0.3);
  tl.fromTo(echo, { opacity: 0.6, scale: 1 }, { opacity: 0, scale: 1.07, duration: 0.55, ease: "expo.out", immediateRender: false }, hit - 0.02);
  if (rule) tl.fromTo(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, hit + 0.05);
  if (rule) tl.set(rule, { scaleX: 0 }, 0);
  subEls.forEach((e, i) => UI.enter(tl, e, hit + 0.12 + i * 0.07, "rise", { d: 0.45, dy: 8 }));
  UI.drift(tl, G, hit + 0.4, t.exitAt);
  UI.leave(tl, card);
};
