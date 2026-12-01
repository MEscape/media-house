/* sc_calendar_flip: a date as a calendar page. Spec: {date, label?, sub?, beats?}  (date "3. Dezember" / "3.12.")
   A full-screen scene on the channel's grid ground: the page flies in tilted and settles, the month
   flips from the one before to the right one, the day number drops in and bounces, the screen shakes,
   a yellow chip with the label or the long date pops on.  Everything leaves with a flip-away. */
SKINS.sc_calendar_flip = (P, K, tl) => {
  const C = P.colors, S = (P.content && P.content.scene) || {}, T = K.timing(0.45), k = SH.rate(), W = P.w, H = P.h;
  const MON = ["JANUAR", "FEBRUAR", "MÄRZ", "APRIL", "MAI", "JUNI", "JULI", "AUGUST", "SEPTEMBER", "OKTOBER", "NOVEMBER", "DEZEMBER"];
  const raw = String(S.date == null ? "" : S.date).trim();
  const m = /^(\d{1,2})\.\s*(\d{1,2})\.?/.exec(raw);
  const named = MON.findIndex((n) => raw.toUpperCase().indexOf(n) >= 0);
  const dm = /^(\d{1,2})\./.exec(raw);
  const day = m ? Number(m[1]) : (named >= 0 && dm ? Number(dm[1]) : 0);
  const mon = m ? Number(m[2]) - 1 : named;
  const ok = day >= 1 && day <= 31 && mon >= 0 && mon <= 11;
  const label = String(S.label == null ? "" : S.label).trim();
  const sub = String(S.sub != null ? S.sub : (label || (ok ? day + ". " + MON[mon][0] + MON[mon].slice(1).toLowerCase() : raw))).toUpperCase();
  const z = Math.min(1, W / 1080);
  K.ground(tl, T.imp * 0.3, T);

  const card = SH.box(W / 2, H * 0.4, 760, 800, { background: "#fff", borderRadius: "56px", boxShadow: "0 40px 70px rgba(0,0,0,.35)", overflow: "hidden" });
  const band = K.div({ left: "0px", top: "0px", width: "100%", height: "230px", background: C.red }, card);
  [150, 570].forEach((x) => K.div({ left: x + "px", top: "-26px", width: "40px", height: "110px", background: "#333", borderRadius: "20px" }, card));
  const bandText = (s) => { const e = K.div(SH.txt(ok ? 110 : 84, "#fff", { left: "0px", top: "62px", width: "100%" }, "heavy"), band); e.textContent = s; return e; };
  const m1 = bandText(ok ? MON[(mon + 11) % 12] : "DATUM"), m2 = bandText(ok ? MON[mon] : "DATUM");
  const dayEl = K.div(SH.txt(ok ? 470 : 150, "#14141c", { left: "0px", top: ok ? "230px" : "420px", width: "100%" }, "heavy"), card);
  dayEl.textContent = ok ? String(day) : raw.toUpperCase();
  if (!ok) dayEl.style.fontSize = SH.fit(raw.toUpperCase(), 680, 150, 50) + "px";
  const subChip = SH.chip(sub.length > 22 ? sub.slice(0, 22) : sub, W / 2, H * 0.66, Math.min(980, 120 + sub.length * 52), 120, C.yellow, "#14141c", 78, K.stage);

  const t0 = 0.02;
  SH.pop(tl, card, { y: 1500, rotation: -16, scale: 0.55 }, { y: 0, rotation: -3, scale: 1, duration: 0.7 * k + 0.1, ease: "back.out(1.3)" }, t0);
  gsap.set(m2, { autoAlpha: 0 });
  tl.to(m1, { rotationX: -90, autoAlpha: 0, duration: 0.18, ease: "power2.in", transformOrigin: "50% 100%" }, (0.62 * k) + 0.05);
  SH.pop(tl, m2, { rotationX: 90, autoAlpha: 0 }, { rotationX: 0, autoAlpha: 1, duration: 0.24, ease: "back.out(2)", transformOrigin: "50% 0%" }, (0.8 * k) + 0.05);
  SH.pop(tl, dayEl, { y: -620, scale: 1.7, autoAlpha: 0 }, { y: 0, scale: 1, autoAlpha: 1, duration: 0.7 * k + 0.1, ease: "bounce.out" }, (0.78 * k) + 0.05);
  SH.shake(tl, 1.2 * k + 0.1, 14, 0.22);
  SH.pop(tl, subChip, { scale: 0, rotation: 8 }, { scale: 1, rotation: -2, duration: 0.5, ease: "elastic.out(1,0.55)" }, 1.25 * k + 0.1);
  tl.to(card, { rotation: 2.5, duration: 0.9 * k + 0.1, ease: "sine.inOut", yoyo: true, repeat: 1 }, 1.0 * k + 0.1);
  tl.to([card, subChip], { y: "-=420", rotation: 14, autoAlpha: 0, scale: 0.8, duration: T.ex, ease: "power2.in" }, T.exitAt);
};
