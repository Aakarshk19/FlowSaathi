import { api, refreshSession, setSignedOutHandler } from "./api.js";
import { clear, disclaimer, h, spinner, toast, put } from "./ui.js";
import { renderAuth } from "./views/auth.js";
import { renderCalendar } from "./views/calendar.js";
import { renderChat } from "./views/chat.js";
import { renderCycle } from "./views/cycle.js";
import { renderDashboard } from "./views/dashboard.js";
import { renderMood } from "./views/mood.js";
import { renderProfile } from "./views/profile.js";

const root = document.getElementById("app");
const ROUTES = [
  { path: "/", label: "Home", icon: "🏠", view: renderDashboard },
  { path: "/calendar", label: "Calendar", icon: "📅", view: renderCalendar },
  { path: "/mood", label: "Mood", icon: "💜", view: renderMood },
  { path: "/chat", label: "Ask Saathi", icon: "💬", view: renderChat },
  { path: "/cycle", label: "Cycle", icon: "🌙", view: renderCycle },
  { path: "/profile", label: "Profile", icon: "⚙️", view: renderProfile },
];
const ctx = { user: null, status: null };
let mainEl = null;
let renderToken = 0;

const currentPath = () => (location.hash.replace(/^#/, "") || "/").split("?")[0];
export const navigate = (path) => { location.hash = path; };
ctx.navigate = navigate;
ctx.refreshUser = async () => { ctx.user = await api.me(); return ctx.user; };

async function showView() {
  if (!mainEl) return;
  const route = ROUTES.find((r) => r.path === currentPath()) || ROUTES[0];
  document.querySelectorAll(".nav a").forEach((a) => {
    const active = a.dataset.path === route.path;
    a.classList.toggle("active", active);
    active ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current");
  });
  const token = ++renderToken;
  put(clear(mainEl), spinner());
  try {
    const page = h("div", {});
    await route.view(page, ctx);
    if (token === renderToken) put(clear(mainEl), page, route.path === "/chat" ? "" : disclaimer());
  } catch (error) {
    if (token === renderToken) {
      put(clear(mainEl), h("div", { class: "card" }, h("h2", {}, "Something went wrong"), h("p", { class: "muted" }, error.message || "Please try again."), h("button", { class: "btn", onclick: showView }, "Try again")));
    }
  }
}

function showShell() {
  mainEl = h("main", { class: "main", id: "main" });
  put(clear(root), 
    h("div", { class: "shell" },
      h("nav", { class: "sidebar", "aria-label": "Main" },
        h("div", { class: "brand" }, "🌸 FlowSaathi"),
        h("div", { class: "nav" }, ROUTES.map((r) => h("a", { href: `#${r.path}`, "data-path": r.path }, h("span", { class: "ic", "aria-hidden": "true" }, r.icon), r.label))),
        h("div", { class: "spacer" }),
        h("button", { class: "btn ghost signout", onclick: signOut }, "Sign out")),
      mainEl));
  showView();
}

function showAuth() {
  mainEl = null;
  renderAuth(root, ctx, async () => { await ctx.refreshUser(); if (!location.hash) navigate("/"); showShell(); });
}

async function signOut() {
  await api.logout().catch(() => {});
  ctx.user = null;
  showAuth();
}

setSignedOutHandler(() => { if (ctx.user) toast("Your session ended. Please sign in again.", "error"); ctx.user = null; showAuth(); });
window.addEventListener("hashchange", showView);

(async function boot() {
  put(clear(root), spinner("Starting FlowSaathi…"));
  ctx.status = await api.status().catch(() => ({ assistant: { configured: false }, disclaimer: "" }));
  if (await refreshSession()) {
    try { await ctx.refreshUser(); showShell(); return; } catch { /* fall through */ }
  }
  showAuth();
})();
