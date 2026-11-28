/* sc_pinned_comment: a viewer comment shown as a pinned card (channel design, no platform look).
   Spec: {name, text, label?, time?, likes?, reply?: {name, text}, beats?}
   A pin row ("Angepinnt" by default), the commenter (initials), the comment (wraps to five lines),
   a likes count; the optional creator reply lands on the beat, indented on a hairline, its initials
   tile in the accent. */
SKINS.sc_pinned_comment = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const name = String(S.name == null ? "" : S.name).trim();
  const body = String(S.text == null ? "" : S.text).trim();
  const pinLabel = S.label != null && String(S.label).trim() ? String(S.label).trim() : "Angepinnt";
  const when = S.time != null ? String(S.time).trim() : "";
  const likes = S.likes != null && String(S.likes).trim() !== "" ? UI.parse(S.likes) : null;
  const rep = S.reply && typeof S.reply === "object" && S.reply.text != null && String(S.reply.text).trim()
    ? { name: String(S.reply.name == null ? "" : S.reply.name).trim(), text: String(S.reply.text).trim() } : null;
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
  const initials = (s) => s.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => Array.from(w)[0].toUpperCase()).join("") || "•";
  const ico = (parent, d, x, y, size, color) => {
    const sv = K.svgBox(size, size, parent, { left: x + "px", top: y + "px" });
    K.svg("path", { d, fill: "none", stroke: color, "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round",
      transform: `scale(${size / 24})`, "vector-effect": "non-scaling-stroke" }, sv.svg);
    return sv.box;
  };
  const PIN = "M9 3.5h6l-1 6.5 3.5 3.5h-11L10 10zM12 13.5V21";
  const THUMB = "M7.5 10.5v9h-3v-9zM7.5 10.5l4-7c1.6 0 2.6 1.1 2.3 2.7l-.7 3.8h5.4a2 2 0 0 1 2 2.4l-1.3 6.2a2.4 2.4 0 0 1-2.4 1.9H7.5";

  const W = 560, pad = 28, av = 48, tx = pad + av + 16, tw = W - tx - pad;
  const tSize = body.length > 160 ? 22 : 25, tLh = Math.round(tSize * 1.4);
  const lines = wrap(body, tSize, UI.F.regular, tw, 5);
  let y = pad + 30 + 16;
  const headY = y; y += 30 + 8;
  const textY = y; y += lines.length * tLh;
  const actY = y + 10; y = actY + 30;
  let repY = 0, rLines = [];
  const rx = tx + 22, rtx = rx + 40 + 12, rtw = W - rtx - pad;
  if (rep) { rLines = wrap(rep.text, 21, UI.F.regular, rtw, 3); repY = y + 20; y = repY + 30 + 4 + rLines.length * 30; }
  const H = y + pad;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H, { r: T.r.xl });

  const pin = UI.el({ left: pad + "px", top: pad + "px", width: (W - pad * 2) + "px", height: "30px" }, card);
  ico(pin, PIN, 0, 2, 22, T.accent);
  UI.label(pin, wrap(pinLabel.toUpperCase(), 17, UI.F.bold, W - pad * 2 - 40, 1)[0], 32, 3, { size: 17, color: T.ink3 });
  const av1 = UI.el({ left: pad + "px", top: headY + "px", width: av + "px", height: av + "px", borderRadius: "50%", background: T.raised, border: `1px solid ${T.line}`, boxSizing: "border-box" }, card);
  UI.text(av1, initials(name), { left: "0px", top: "0px", width: (av - 2) + "px", lineHeight: (av - 2) + "px", textAlign: "center", fontSize: "19px", color: T.ink2 });
  const head = UI.el({ left: tx + "px", top: headY + "px", width: tw + "px", height: "30px" }, card);
  const nm = wrap(name, 21, UI.F.bold, tw - (when ? 150 : 0), 1)[0];
  UI.text(head, nm, { left: "0px", top: "0px", lineHeight: "30px", fontSize: "21px", color: T.ink });
  if (when) UI.text(head, wrap(when, 18, UI.F.regular, 140, 1)[0], { left: (UI.measure(nm, 21, UI.F.bold) + 12) + "px", top: "1px", lineHeight: "30px", fontSize: "18px", fontFamily: UI.F.regular, color: T.ink3 });
  const tEls = lines.map((l, i) => UI.text(card, l, { left: tx + "px", top: (textY + i * tLh) + "px", lineHeight: tLh + "px", fontSize: tSize + "px", fontFamily: UI.F.regular }));
  const act = UI.el({ left: tx + "px", top: actY + "px", width: tw + "px", height: "30px" }, card);
  let lx = 0;
  if (likes) {
    ico(act, THUMB, 0, 3, 22, T.ink2);
    UI.text(act, UI.fmt(likes.num, likes.dec, true), { left: "32px", top: "0px", lineHeight: "30px", fontSize: "19px", color: T.ink2, fontVariantNumeric: "tabular-nums" });
    lx = 32 + UI.measure(UI.fmt(likes.num, likes.dec, true), 19, UI.F.bold) + 28;
  }
  UI.text(act, "Antworten", { left: lx + "px", top: "0px", lineHeight: "30px", fontSize: "18px", letterSpacing: "0.02em", color: T.ink3 });
  let repEl = null;
  if (rep) {
    repEl = UI.el({ left: "0px", top: repY + "px", width: W + "px", height: (H - repY - pad) + "px" }, card);
    const rule = UI.el({ left: (tx + 4) + "px", top: "0px", width: "2px", height: (H - repY - pad) + "px", borderRadius: "1px", background: T.line, transformOrigin: "50% 0" }, repEl);
    repEl._rule = rule;
    const a2 = UI.el({ left: rx + "px", top: "0px", width: "40px", height: "40px", borderRadius: "50%", background: T.accent }, repEl);
    UI.text(a2, initials(rep.name), { left: "0px", top: "0px", width: "40px", lineHeight: "40px", textAlign: "center", fontSize: "16px", color: "#111" });
    UI.text(repEl, wrap(rep.name, 19, UI.F.bold, rtw, 1)[0], { left: rtx + "px", top: "4px", lineHeight: "30px", fontSize: "19px", color: T.ink });
    rLines.forEach((l, i) => UI.text(repEl, l, { left: rtx + "px", top: (34 + i * 30) + "px", lineHeight: "30px", fontSize: "21px", fontFamily: UI.F.regular, color: T.ink2 }));
  }

  /* choreography */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6, dy: 18 });
  UI.enter(tl, pin, t.inAt + 0.1, "mask", { d: 0.5 });
  UI.enter(tl, av1, t.inAt + 0.14, "scale", { d: 0.45, from: 0.85 });
  UI.enter(tl, head, t.inAt + 0.18, "rise", { d: 0.45, dy: 8 });
  tEls.forEach((e, i) => UI.enter(tl, e, t.inAt + 0.24 + i * 0.06, "rise", { d: 0.5, dy: 10 }));
  UI.enter(tl, act, t.inAt + 0.3 + tEls.length * 0.06, "rise", { d: 0.45, dy: 6 });
  if (repEl) {
    const at = UI.beats(1, Math.max(t.imp + 0.4, t.inAt + 0.9), t.exitAt - 0.7)[0];
    /* the card grows to make room, then the reply lands */
    tl.fromTo(card, { height: (repY - 20 + pad) + "px" }, { height: H + "px", duration: 0.45, ease: "power3.inOut", immediateRender: false }, at - 0.2);
    tl.set(card, { height: (repY - 20 + pad) + "px" }, 0);
    UI.enter(tl, repEl, at + 0.1, "rise", { d: 0.5, dy: 12 });
    tl.fromTo(repEl._rule, { scaleY: 0 }, { scaleY: 1, duration: 0.6, ease: "expo.out", immediateRender: false }, at + 0.1);
  }
  UI.drift(tl, G, t.imp + 0.5, t.exitAt);
  UI.leave(tl, card);
};
