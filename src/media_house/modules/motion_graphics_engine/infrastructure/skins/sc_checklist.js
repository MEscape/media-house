/* sc_checklist: a list whose items tick off one by one. Spec:
   {items: [text | {text, done?}], title?, beats?}
   Items set as rows with an open ring; on each beat the ring fills green, the tick draws itself
   and the row brightens.  Items with done: false stay open (they are named, not met).  A thin
   progress rule and an "n/N" count close the card. */
SKINS.sc_checklist = (P, K, tl) => {
  const S = UI.spec, T = UI.T, t = UI.time(0.35);
  const items = (S.items || []).map((it) => (it && typeof it === "object" ? { text: String(it.text == null ? "" : it.text), done: it.done !== false }
    : { text: String(it == null ? "" : it), done: true })).filter((it) => it.text.trim()).slice(0, 8);
  const title = S.title ? String(S.title) : "";
  const wrap = (s, size, fam, w) => {
    const out = []; let cur = "";
    for (const wd of String(s).split(/\s+/).filter(Boolean)) {
      const nx = cur ? cur + " " + wd : wd;
      if (cur && UI.measure(nx, size, fam) > w) { out.push(cur); cur = wd; } else cur = nx;
    }
    if (cur) out.push(cur);
    return out;
  };
  const W = 560, pad = 32, ring = 36, tx = pad + ring + 18, maxTxt = W - tx - pad;
  const size = items.length > 5 ? 24 : 28, lh = Math.round(size * 1.25);
  /* each row: up to 2 lines, the second ending in an ellipsis when the text runs longer */
  const rows = items.map((it) => {
    let s = it.text, lines = wrap(s, size, UI.F.bold, maxTxt);
    if (lines.length > 2) {
      let second = lines.slice(1).join(" ");
      while (second.includes(" ") && UI.measure(second + "…", size, UI.F.bold) > maxTxt) second = second.replace(/\s+\S+$/, "");   // whole words first
      while (second.length > 1 && UI.measure(second + "…", size, UI.F.bold) > maxTxt) second = second.slice(0, -1).trimEnd();
      lines = [lines[0], second + "…"];
    }
    lines = lines.map((l) => (UI.measure(l, size, UI.F.bold) > maxTxt ? l.slice(0, Math.max(1, Math.floor(l.length * maxTxt / UI.measure(l, size, UI.F.bold)) - 1)) + "…" : l));
    return { lines, h: Math.max(ring, lines.length * lh) + 22 };
  });
  const headH = title ? 72 : 24, footH = 64;
  const H = headH + rows.reduce((a, r) => a + r.h, 0) + footH;
  const R = UI.room(W, H), G = R.g;
  const card = UI.panel(G, 0, 0, W, H);
  const lab = title ? UI.label(card, title.length > 34 ? title.slice(0, 33) + "…" : title, pad, 28, { size: 20, color: T.ink2, w: W - pad * 2 }) : null;
  let y = headH;
  const rowEls = rows.map((r, i) => {
    const g = UI.el({ left: "0px", top: y + "px", width: W + "px", height: r.h + "px" }, card);
    const cy = (r.h - ring) / 2;
    const open = UI.el({ left: pad + "px", top: cy + "px", width: ring + "px", height: ring + "px", borderRadius: "50%", boxSizing: "border-box",
      border: `2px solid ${T.ink4}` }, g);
    const fill = UI.el({ left: pad + "px", top: cy + "px", width: ring + "px", height: ring + "px", borderRadius: "50%", background: T.good, opacity: 0 }, g);
    const sv = K.svg("svg", { width: ring, height: ring, viewBox: "0 0 24 24" }, fill);
    const tick = K.svg("path", { d: "M6.5 12.5l3.6 3.6 7.4-8", fill: "none", stroke: "#0B0C0E", "stroke-width": 2.6, "stroke-linecap": "round",
      "stroke-linejoin": "round", pathLength: 1, "stroke-dasharray": "1 2", "stroke-dashoffset": 1 }, sv);
    const ty = (r.h - r.lines.length * lh) / 2;
    const txt = r.lines.map((l, k) => UI.text(g, l, { left: tx + "px", top: (ty + k * lh) + "px", fontSize: size + "px", lineHeight: lh + "px", color: T.ink2 }));
    if (i > 0) UI.hairline(g, tx, 0, W - tx - pad, { color: T.line2 });
    y += r.h;
    return { g, open, fill, tick, txt, done: items[i].done };
  });
  const track = UI.el({ left: pad + "px", top: (y + 26) + "px", width: (W - pad * 2 - 88) + "px", height: "4px", borderRadius: "2px", background: T.line2 }, card);
  const prog = UI.el({ left: "0px", top: "0px", width: "100%", height: "4px", borderRadius: "2px", background: T.good, transformOrigin: "0 50%" }, track);
  const count = UI.text(card, "0/" + items.length, { left: (W - pad - 80) + "px", width: "80px", textAlign: "right", top: (y + 12) + "px", fontSize: "24px",
    color: T.ink2, fontVariantNumeric: "tabular-nums" });

  /* choreography: card rises, rows follow 70 ms apart, each met item ticks on its beat */
  UI.enter(tl, card, t.inAt, "rise", { d: 0.6 });
  if (lab) UI.enter(tl, lab, t.inAt + 0.1, "mask", { d: 0.5 });
  rowEls.forEach((r, i) => UI.enter(tl, r.g, t.inAt + 0.12 + i * 0.07, "rise", { d: 0.5, dy: 10 }));
  tl.set(prog, { scaleX: 0 }, 0);
  const doneRows = rowEls.filter((r) => r.done), st = { k: 0 };
  const show = () => { count.textContent = Math.round(st.k) + "/" + items.length; };
  const at = UI.beats(doneRows.length, Math.max(t.imp, t.inAt + 0.3 + rowEls.length * 0.07), t.exitAt - 0.6);
  doneRows.forEach((r, i) => {
    const b = at[i];
    tl.fromTo(r.fill, { opacity: 0, scale: 0.7 }, { opacity: 1, scale: 1, duration: 0.4, ease: "back.out(1.4)", immediateRender: false }, b);
    tl.fromTo(r.tick, { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: 0.35, ease: "power2.out", immediateRender: false }, b + 0.12);
    tl.to(r.open, { opacity: 0, duration: 0.2 }, b);
    r.txt.forEach((e) => tl.to(e, { color: T.ink, duration: 0.3 }, b + 0.05));
    tl.to(prog, { scaleX: (i + 1) / items.length, duration: 0.5, ease: "expo.out" }, b + 0.05);
    tl.to(st, { k: i + 1, duration: 0.01, onUpdate: show }, b + 0.1);
  });
  UI.drift(tl, G, t.imp + 0.6, t.exitAt);
  UI.leave(tl, card);
};
