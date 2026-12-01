/* short_kit: the punchy comic vocabulary of a 9:16 Short, shared by the Shorts scene parts (sc_*).
   Same palette, faces and grid ground as the rest of the channel (P.colors, P.fonts, K.ground); only
   the motion is louder: slam-ins with overshoot, a decaying screen shake, letters that tumble in,
   starbursts with a counting price. Deterministic: no clock, no random source (K.rng is seeded).
   Pictures are CSS backgrounds: the render captures those reliably in every worker. */
const SH = (() => {
  const INK = "#14141c";
  /* a box positioned by its CENTRE */
  function box(x, y, w, h, css, parent) {
    const d = K.div(Object.assign({ left: x + "px", top: y + "px", width: w + "px", height: h + "px" }, css || {}), parent);
    gsap.set(d, { xPercent: -50, yPercent: -50 });
    return d;
  }
  /* text style: the heavy face for big words, the body face (Poppins ExtraBold) for chips and labels */
  function txt(size, color, extra, role) {
    return Object.assign({ fontFamily: K.font(role || "body"), fontSize: size + "px", color, lineHeight: 1.0, whiteSpace: "nowrap",
      textAlign: "center", letterSpacing: "0px" }, extra || {});
  }
  const outline = (px) => ({ WebkitTextStroke: px + "px " + INK, paintOrder: "stroke fill", textShadow: "0 12px 0 rgba(0,0,0,.5)" });
  /* a picture as a CSS background (contain) */
  function pic(src, css, parent) {
    return K.div(Object.assign({ background: "url(" + src + ") center / contain no-repeat" }, css || {}), parent);
  }
  /* the start state holds from frame 0 (nothing shows before its moment); the tween never reads an earlier state */
  function pop(tl, el, from, to, t) {
    gsap.set(el, from);
    tl.fromTo(el, from, Object.assign({ immediateRender: false }, to), t);
  }
  /* visible only between t0 and t1 */
  function show(tl, el, t0, t1) {
    gsap.set(el, { autoAlpha: 0 });
    tl.set(el, { autoAlpha: 1 }, t0);
    tl.set(el, { autoAlpha: 0 }, t1);
  }
  /* the whole layer shakes, decaying */
  const shake = (tl, t, amp, dur) => K.shake(tl, K.stage, t, amp, Math.max(2, Math.round(dur / 0.035)), 0.035);
  /* comic starburst as an svg string */
  function burst(r, points, fill, stroke) {
    let p = "";
    for (let i = 0; i < points * 2; i++) {
      const a = (Math.PI * i) / points, rr = i % 2 ? r * 0.8 : r;
      p += (i ? "L" : "M") + (r + Math.cos(a) * rr).toFixed(1) + " " + (r + Math.sin(a) * rr).toFixed(1);
    }
    return `<svg width="${r * 2}" height="${r * 2}" viewBox="0 0 ${r * 2} ${r * 2}" style="position:absolute;left:0;top:0;overflow:visible"><path d="${p}Z" fill="${fill}" stroke="${stroke}" stroke-width="8" stroke-linejoin="round"/></svg>`;
  }
  /* a rounded chip with a hard shadow; returns the box */
  function chip(text, x, y, w, h, bg, fg, size, parent) {
    const c = box(x, y, w, h, { background: bg, borderRadius: Math.round(h * 0.26) + "px", boxShadow: "0 12px 0 rgba(0,0,0,.4)" }, parent);
    const t = K.div(txt(Math.min(size, fit(text, w * 0.9, size, 28, "body")), fg, { left: "0px", top: "0px", width: "100%", height: "100%", lineHeight: h + "px" }), c);
    t.textContent = text;
    return c;
  }
  /* largest font size (<= max) at which `text` fits `w` px in the heavy face */
  function fit(text, w, max, min, role) {
    const cv = document.createElement("canvas").getContext("2d");
    let s = max;
    while (s > (min || 20)) { cv.font = s + "px " + K.font(role || "heavy"); if (cv.measureText(text).width <= w) break; s -= 2; }
    return s;
  }
  /* the spoken moments of the part (spec.beats, local seconds), clamped inside the hold */
  function beats(n, first, last) {
    const T = K.timing(0.4), b = ((P.content.scene || {}).beats || []).map(Number).filter((x) => isFinite(x));
    const lo = first == null ? T.imp : first, hi = Math.max(lo, last == null ? T.exitAt - 0.4 : last);
    const out = [];
    for (let i = 0; i < n; i++) out.push(Math.min(Math.max(i < b.length ? b[i] : lo + (hi - lo) * (n <= 1 ? 0 : i / (n - 1)), lo), hi));
    return out;
  }
  /* a hold shorter than the design (2.6 s): everything scales down in time, never up */
  const rate = () => Math.min(1, P.duration / 2.6);
  return { INK, box, txt, outline, pic, pop, show, shake, burst, chip, fit, beats, rate };
})();
