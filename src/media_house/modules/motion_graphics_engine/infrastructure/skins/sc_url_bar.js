/* sc_url_bar: a generic, invented address field (no real browser or brand look). Spec: {url, label?, beats?}
   The field rises with a soft focus ring, the address is typed (over spec.beats[0..last] when given),
   the caret then blinks, the domain is marked in the accent and the path recedes to grey.
   label: an optional quiet chip above the field. */
SKINS.sc_url_bar = (P, K, tl) => {
  const S = UI.spec, T = UI.T, L = UI.L, t = UI.time(0.3);
  const full0 = String(S.url == null ? "" : S.url).trim().replace(/^[a-z][a-z0-9+.-]*:\/\//i, "");
  const label = S.label != null ? String(S.label).trim() : "";
  const W = 1690, H = 238, FH = 88, padL = 30, iconS = 32, gap = 16, btn = 56, padR = 16;
  const R = UI.room(W, H, "center", "bottom"), G = R.g;
  const textX = padL + iconS + gap, maxTextW = W - textX - btn - padR - 28;
  const size = UI.fitSize(full0, maxTextW, 38, 26, UI.F.regular);
  /* too long even small: keep the domain, shorten the path with an ellipsis */
  let full = full0;
  if (UI.measure(full, size, UI.F.regular) > maxTextW) {
    const chars = Array.from(full0);
    while (chars.length > 4 && UI.measure(chars.join("") + "…", size, UI.F.regular) > maxTextW) chars.pop();
    full = chars.join("") + "…";
  }
  const cut = full.indexOf("/"), dom = cut < 0 ? full : full.slice(0, cut), path = cut < 0 ? "" : full.slice(cut);
  const textW = UI.measure(full, size, UI.F.regular);
  const w = Math.round(Math.max(720, Math.min(W, textX + textW + 40 + btn + padR)));
  const x = Math.round((W - w) / 2), y = H - FH - 30;

  /* the field: light UI, pill, soft depth; the focus ring is a separate soft halo */
  const ring = UI.el({ left: (x - 6) + "px", top: (y - 6) + "px", width: (w + 12) + "px", height: (FH + 12) + "px", borderRadius: (FH + 12) / 2 + "px",
    boxSizing: "border-box", border: "2px solid rgba(47,107,255,.62)", boxShadow: "0 0 0 7px rgba(47,107,255,.18)" }, G);
  const field = UI.el({ left: x + "px", top: y + "px", width: w + "px", height: FH + "px", borderRadius: FH / 2 + "px", background: L.card,
    boxShadow: "0 18px 44px rgba(0,0,0,.38), 0 2px 6px rgba(0,0,0,.22)" }, G);
  UI.icon(field, "lock", padL, (FH - iconS) / 2, iconS, L.ink2, 2);
  const row = UI.el({ left: textX + "px", top: "0px", height: FH + "px", display: "flex", alignItems: "center", whiteSpace: "pre",
    fontFamily: UI.F.regular, fontSize: size + "px", color: L.ink, letterSpacing: "0px" }, field);
  const mk = (css) => { const s = document.createElement("span"); Object.assign(s.style, css); row.appendChild(s); return s; };
  const dSpan = mk({ display: "inline-block", padding: "0 4px", margin: "0 -4px", borderRadius: "6px", lineHeight: (size * 1.5) + "px",
    backgroundImage: "linear-gradient(rgba(244,222,25,.62), rgba(244,222,25,.62))", backgroundRepeat: "no-repeat", backgroundSize: "0% 100%" });
  const pSpan = mk({ display: "inline-block", color: L.ink });
  const caretEl = mk({ display: "inline-block", width: "3px", height: Math.round(size * 1.1) + "px", marginLeft: "3px", borderRadius: "2px", background: L.focus });
  /* the go button: a neutral round key with an arrow */
  const go = UI.el({ left: (w - padR - btn) + "px", top: ((FH - btn) / 2) + "px", width: btn + "px", height: btn + "px", borderRadius: "50%", background: L.bg }, field);
  UI.icon(go, "arrow", (btn - 26) / 2, (btn - 26) / 2, 26, L.ink2, 2.2);
  let chip = null;
  if (label) {
    chip = UI.chip(G, label, x + 12, y - 52, { size: 16, bg: "rgba(16,17,20,.82)", color: T.ink, line: T.line });
  }

  /* timing */
  const chars = Array.from(full), n = chars.length, nd = Array.from(dom).length;
  const given = (S.beats || []).map(Number).filter((v) => isFinite(v));
  let ts = t.inAt + 0.38, te = ts + Math.min(1.3, Math.max(0.45, n * 0.034));
  if (given.length >= 2) { ts = Math.max(t.inAt + 0.3, given[0]); te = Math.max(ts + 0.3, given[given.length - 1]); }
  te = Math.min(te, t.exitAt - 0.75); ts = Math.min(ts, te - 0.2);
  const hl = te + 0.15;

  UI.enter(tl, field, t.inAt, "rise", { d: 0.55, dy: 16 });
  tl.fromTo(ring, { opacity: 0, scale: 1.02 }, { opacity: 1, scale: 1, duration: 0.45, ease: "power3.out", immediateRender: false }, t.inAt + 0.22);
  tl.set(ring, { opacity: 0 }, 0);
  if (chip) UI.enter(tl, chip, t.inAt + 0.1, "rise", { d: 0.5, dy: 10 });
  const st = { k: 0 };
  const show = () => { const k = Math.round(st.k); dSpan.textContent = chars.slice(0, Math.min(k, nd)).join(""); pSpan.textContent = chars.slice(nd, Math.max(nd, k)).join(""); };
  dSpan.textContent = ""; pSpan.textContent = "";
  tl.fromTo(st, { k: 0 }, { k: n, duration: te - ts, ease: "none", immediateRender: false, onUpdate: show }, ts);
  tl.set(st, { k: 0, onComplete: show }, 0);
  /* caret: steady while typing, blinks when idle */
  for (let b = t.inAt; b < ts - 0.05; b += 0.53) tl.set(caretEl, { opacity: Math.round((b - t.inAt) / 0.53) % 2 ? 0 : 1 }, b);
  tl.set(caretEl, { opacity: 1 }, ts);
  for (let b = te + 0.4; b < t.exitAt; b += 0.53) tl.set(caretEl, { opacity: Math.round((b - te - 0.4) / 0.53) % 2 ? 1 : 0 }, b);
  /* the domain is marked, the path recedes */
  tl.fromTo(dSpan, { backgroundSize: "0% 100%" }, { backgroundSize: "100% 100%", duration: 0.5, ease: "power3.inOut", immediateRender: false }, hl);
  if (path) tl.to(pSpan, { color: L.ink3, duration: 0.4, ease: "power2.out" }, hl + 0.1);
  tl.to(ring, { opacity: 0.7, duration: 0.6, ease: "power2.out" }, hl + 0.3);
  UI.drift(tl, G, hl + 0.3, t.exitAt);
  [field, ring, chip].filter(Boolean).forEach((e) => tl.to(e, { opacity: 0, y: 10, duration: t.ex, ease: "power2.in" }, t.exitAt));
};
