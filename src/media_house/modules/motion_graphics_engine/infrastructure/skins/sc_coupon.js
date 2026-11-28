/* sc_coupon: a discount code as a ticket. Spec: {code, label?, value?, beats?}
   A perforated ticket rises in the lower band; the code is typed letter by letter into a dashed
   slot (over spec.beats[0..last] when given: the moments the speaker says it), then a light sweep
   runs over the ticket. value: an optional badge ("-5 %") that stamps in after the code. label:
   the eyebrow ("Rabattcode"). The code is set in monospace caps so every letter reads. */
SKINS.sc_coupon = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.3);
  const code = String(S.code == null ? "" : S.code).trim().toUpperCase();
  const label = String(S.label == null ? "Rabattcode" : S.label).trim();
  const value = S.value != null ? String(S.value).trim() : "";
  const W = 1690, H = 260;
  const R = UI.room(W, H, "center", "bottom"), G = R.g;
  const mono = "'JetBrains Mono','DejaVu Sans Mono',Consolas,monospace";
  const size = UI.fitSize(code, 620, 64, 34, mono);
  const codeW = Math.max(260, UI.measure(code, size, mono) + 64);
  const badge = value ? 150 : 0;
  const w = Math.round(Math.min(W, 64 + 250 + codeW + (badge ? badge + 40 : 0) + 48)), h = 150;
  const x = Math.round((W - w) / 2), y = H - h - 26;
  const accent = T.accent;

  const ticket = UI.el({ left: x + "px", top: y + "px", width: w + "px", height: h + "px", borderRadius: "18px", overflow: "hidden",
    background: "linear-gradient(135deg, rgba(24,24,28,.96), rgba(12,12,14,.96))", border: "1px solid rgba(255,255,255,.10)",
    boxShadow: "0 22px 54px rgba(0,0,0,.5), 0 0 0 1px rgba(0,0,0,.4)" }, G);
  /* the stub: accent block with the eyebrow, cut off by a perforation */
  const stubW = 250;
  const stub = UI.el({ left: "0px", top: "0px", width: stubW + "px", height: h + "px",
    background: `linear-gradient(160deg, ${accent}, rgba(0,0,0,.25))` }, ticket);
  UI.el({ left: "28px", top: "38px", fontFamily: UI.F.bold, fontSize: "20px", letterSpacing: "3px", color: "rgba(17,17,17,.72)",
    textTransform: "uppercase", whiteSpace: "nowrap" }, stub).textContent = label;
  UI.el({ left: "28px", top: "70px", fontFamily: UI.F.bold, fontSize: "40px", color: "#111", whiteSpace: "nowrap" }, stub).textContent = "CODE";
  for (let i = 0; i < 9; i++) {
    UI.el({ left: (stubW - 3) + "px", top: (8 + i * 16) + "px", width: "6px", height: "8px", borderRadius: "3px", background: "rgba(10,10,12,.95)" }, ticket);
  }
  /* the slot the code is typed into */
  const slotX = stubW + 32, slotY = (h - 92) / 2;
  const slot = UI.el({ left: slotX + "px", top: slotY + "px", width: codeW + "px", height: "92px", borderRadius: "12px", boxSizing: "border-box",
    border: "2px dashed rgba(255,255,255,.28)", background: "rgba(255,255,255,.04)" }, ticket);
  const txt = UI.el({ left: "0px", top: "0px", width: codeW + "px", height: "92px", display: "flex", alignItems: "center", justifyContent: "center",
    fontFamily: mono, fontWeight: "700", fontSize: size + "px", letterSpacing: "4px", color: "#fff", whiteSpace: "pre" }, slot);
  const caret = UI.el({ left: (codeW / 2) + "px", top: "24px", width: "4px", height: "44px", borderRadius: "2px", background: accent }, slot);
  let stamp = null;
  if (badge) {
    stamp = UI.el({ left: (slotX + codeW + 40) + "px", top: ((h - badge) / 2) + "px", width: badge + "px", height: badge * 0.62 + "px",
      marginTop: (badge * 0.19) + "px", borderRadius: "14px", display: "flex", alignItems: "center", justifyContent: "center",
      background: accent, color: "#111", fontFamily: UI.F.bold, fontSize: "40px", transform: "rotate(-6deg)",
      boxShadow: `0 0 26px ${accent}88` }, ticket);
    stamp.textContent = value;
  }
  const sweep = UI.el({ left: (-0.4 * w) + "px", top: "-20%", width: (0.3 * w) + "px", height: "140%",
    background: "linear-gradient(90deg, rgba(255,255,255,0), rgba(255,255,255,.22), rgba(255,255,255,0))" }, ticket);

  /* timing: type over the spoken code, stamp, sweep */
  const chars = Array.from(code), n = chars.length;
  const given = (S.beats || []).map(Number).filter((v) => isFinite(v));
  let ts = t.inAt + 0.4, te = ts + Math.min(1.2, Math.max(0.5, n * 0.09));
  if (given.length >= 2) { ts = Math.max(t.inAt + 0.3, given[0]); te = Math.max(ts + 0.4, given[given.length - 1]); }
  te = Math.min(te, t.exitAt - 0.9); ts = Math.min(ts, te - 0.3);

  UI.enter(tl, ticket, t.inAt, "rise", { d: 0.55, dy: 22 });
  const st = { k: 0 };
  const show = () => {
    const k = Math.round(st.k);
    txt.textContent = chars.slice(0, k).join("");
    caret.style.transform = `translateX(${UI.measure(chars.slice(0, k).join(""), size, mono) / 2 + 6}px)`;
  };
  txt.textContent = "";
  tl.fromTo(st, { k: 0 }, { k: n, duration: te - ts, ease: "none", immediateRender: false, onUpdate: show }, ts);
  tl.set(st, { k: 0, onComplete: show }, 0);
  for (let b = te + 0.3; b < t.exitAt; b += 0.53) tl.set(caret, { opacity: Math.round((b - te - 0.3) / 0.53) % 2 ? 1 : 0 }, b);
  tl.to(slot, { borderColor: accent, duration: 0.35, ease: "power2.out" }, te + 0.05);
  if (stamp) tl.fromTo(stamp, { opacity: 0, scale: 2.2 }, { opacity: 1, scale: 1, duration: 0.32, ease: "back.out(2.2)", immediateRender: false }, te + 0.2);
  if (stamp) tl.set(stamp, { opacity: 0 }, 0);
  tl.set(sweep, { rotation: 18 }, 0);
  tl.fromTo(sweep, { x: 0 }, { x: 1.7 * w, duration: 0.9, ease: "power2.inOut", immediateRender: false }, te + 0.35);
  UI.drift(tl, G, te + 0.4, t.exitAt);
  tl.to(ticket, { opacity: 0, y: 12, duration: t.ex, ease: "power2.in" }, t.exitAt);
};
