// Tiny DOM helpers. Everything is built with textContent/createElement: no innerHTML anywhere.
export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") el.className = value;
    else if (key.startsWith("on") && typeof value === "function") el.addEventListener(key.slice(2), value);
    else if (key === "style") el.style.cssText = value; // CSSOM assignment is CSP-safe
    else if (key === "value") el.value = value;
    else if (value === true) el.setAttribute(key, "");
    else el.setAttribute(key, value);
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return el;
}

/** Like Element.append but ignores false/null and flattens arrays (what h() does for children). */
export function put(el, ...children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return el;
}

export const clear = (el) => { while (el.firstChild) el.removeChild(el.firstChild); return el; };

export function toast(message, kind = "info") {
  const box = document.getElementById("toasts");
  const item = h("div", { class: `toast ${kind}` }, message);
  box.append(item);
  setTimeout(() => item.remove(), kind === "error" ? 6000 : 3500);
}

export const MOODS = [
  { id: "happy", emoji: "😊", label: "Happy" },
  { id: "calm", emoji: "😌", label: "Calm" },
  { id: "energetic", emoji: "⚡", label: "Energetic" },
  { id: "neutral", emoji: "😐", label: "Neutral" },
  { id: "tired", emoji: "😴", label: "Tired" },
  { id: "anxious", emoji: "😰", label: "Anxious" },
  { id: "sad", emoji: "😢", label: "Sad" },
  { id: "irritable", emoji: "😠", label: "Irritable" },
  { id: "overwhelmed", emoji: "🤯", label: "Overwhelmed" },
];
export const moodEmoji = (id) => MOODS.find((m) => m.id === id)?.emoji ?? "";
export const FLOWS = ["none", "spotting", "light", "medium", "heavy"];
export const SYMPTOMS = ["cramps", "headache", "bloating", "back pain", "breast tenderness", "acne", "nausea", "fatigue", "cravings", "trouble sleeping"];
export const PHASES = {
  menstrual: { label: "Menstrual phase", text: "Bleeding days. Rest, warmth and gentle movement can feel good if you have cramps." },
  follicular: { label: "Follicular phase", text: "The body is preparing an egg for release. Many people feel their energy picking up." },
  ovulation: { label: "Around ovulation", text: "An egg is usually released around now (an estimate). Some people notice clearer, stretchier discharge." },
  luteal: { label: "Luteal phase", text: "The days before the next period. Premenstrual symptoms such as mood changes or bloating are common." },
};

const pad = (n) => String(n).padStart(2, "0");
export const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
export const fromIso = (s) => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
export const fmtDate = (s, opts = { day: "numeric", month: "short" }) => fromIso(s).toLocaleDateString(undefined, opts);
export const fmtLong = (s) => fromIso(s).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
export const monthKey = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;

export function moodPicker(selected, onPick) {
  const wrap = h("div", { class: "mood-picker", role: "group", "aria-label": "How are you feeling?" });
  const render = (current) => {
    clear(wrap);
    for (const m of MOODS) {
      wrap.append(h("button", {
        type: "button", class: `mood-btn${current === m.id ? " selected" : ""}`, "aria-pressed": String(current === m.id), title: m.label,
        onclick: () => { render(m.id); onPick(m.id); },
      }, h("span", { class: "emoji", "aria-hidden": "true" }, m.emoji), h("span", { class: "lbl" }, m.label)));
    }
  };
  render(selected);
  return wrap;
}

export function segmented(options, selected, onPick, label) {
  const wrap = h("div", { class: "segmented", role: "group", "aria-label": label });
  const render = (current) => {
    clear(wrap);
    for (const o of options) {
      wrap.append(h("button", { type: "button", class: current === o ? "on" : "", "aria-pressed": String(current === o), onclick: () => { const next = current === o ? null : o; render(next); onPick(next); } }, o));
    }
  };
  render(selected);
  return wrap;
}

export function modal(title, body, { onClose } = {}) {
  const close = () => { overlay.remove(); onClose?.(); };
  const overlay = h("div", { class: "overlay", onclick: (e) => e.target === overlay && close() },
    h("div", { class: "modal", role: "dialog", "aria-modal": "true", "aria-label": title },
      h("div", { class: "modal-head" }, h("h2", {}, title), h("button", { class: "icon-btn", "aria-label": "Close", onclick: close }, "✕")), body));
  document.body.append(overlay);
  return close;
}

export const spinner = (text = "Loading…") => h("div", { class: "loading" }, h("span", { class: "dot" }), text);
export const disclaimer = () => h("p", { class: "disclaimer" }, "FlowSaathi shares general health information and cycle estimates. It can’t diagnose anything. If you’re worried, please talk to a doctor or nurse.");
