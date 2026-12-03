// autonotes. Helpers for the devices of the notes.
const an = (() => {
  "use strict";
  const SVG = "http://www.w3.org/2000/svg";
  const $ = (id) => document.getElementById(id);
  const f1 = (v) => v.toFixed(1);
  const f2 = (v) => v.toFixed(2);

  function fill(e, attrs, parent, text) {
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }
  // An SVG element.
  const el = (name, attrs, parent, text) => fill(document.createElementNS(SVG, name), attrs, parent, text);
  // An HTML element.
  const h = (name, attrs, parent, text) => fill(document.createElement(name), attrs, parent, text);
  // The JSON data of a <script type="application/json"> element.
  const data = (id) => JSON.parse($(id).textContent);

  // One tooltip for all marks. A mark gives its text in data-tip as "value|label".
  let tip = null;
  function showTip(target, x, y) {
    if (!tip) tip = h("div", { class: "tip", role: "tooltip" }, document.body);
    const [value, label] = target.getAttribute("data-tip").split("|");
    tip.replaceChildren();
    h("b", {}, tip, value);
    if (label) tip.appendChild(document.createTextNode(label));
    tip.style.display = "block";
    const w = tip.offsetWidth, ht = tip.offsetHeight;
    tip.style.left = Math.max(8, Math.min(x + 14, window.innerWidth - w - 8)) + "px";
    tip.style.top = Math.max(8, y - ht - 12) + "px";
  }
  function hideTip() { if (tip) tip.style.display = "none"; }
  function tips(root) {
    root.addEventListener("pointermove", (e) => {
      const t = e.target.closest("[data-tip]");
      if (t) showTip(t, e.clientX, e.clientY); else hideTip();
    });
    root.addEventListener("pointerleave", hideTip);
    root.addEventListener("focusin", (e) => {
      const t = e.target.closest("[data-tip]");
      if (t) { const r = t.getBoundingClientRect(); showTip(t, r.left + r.width / 2, r.top); }
    });
    root.addEventListener("focusout", hideTip);
  }

  // A status mark. A circle with a check mark is good, and a diamond with a cross is bad.
  function marker(parent, good, cx, cy, size, tipText) {
    const attrs = { class: "mark" };
    if (tipText) Object.assign(attrs, { tabindex: "0", "data-tip": tipText, role: "img", "aria-label": tipText.replace("|", ". ") });
    const g = el("g", attrs, parent);
    if (good) {
      el("circle", { class: "g-good", cx, cy, r: size }, g);
      if (size >= 8) el("path", { class: "g-glyph", d: `M${cx - 3.6} ${cy + 0.2} L${cx - 1} ${cy + 2.8} L${cx + 3.8} ${cy - 2.8}` }, g);
    } else {
      const d = size + 1.5;
      el("path", { class: "g-critical", d: `M${cx} ${cy - d} L${cx + d} ${cy} L${cx} ${cy + d} L${cx - d} ${cy} Z` }, g);
      if (size >= 8) el("path", { class: "g-glyph", d: `M${cx - 2.8} ${cy - 2.8} L${cx + 2.8} ${cy + 2.8} M${cx + 2.8} ${cy - 2.8} L${cx - 2.8} ${cy + 2.8}` }, g);
    }
    // A hit area that is larger than the mark.
    if (tipText) el("circle", { class: "hit", cx, cy, r: 14 }, g);
    return g;
  }

  // The status mark as a small picture, for a line of text.
  function icon(good, parent) {
    const svg = el("svg", { viewBox: "0 0 24 24", width: 24, height: 24, "aria-hidden": "true" }, parent);
    marker(svg, good, 12, 12, 9);
    return svg;
  }

  return { $, f1, f2, el, h, data, tips, marker, icon };
})();
