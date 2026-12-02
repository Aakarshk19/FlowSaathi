import { api } from "../api.js";
import { clear, h, put } from "../ui.js";

export function renderAuth(root, ctx, onSuccess) {
  let mode = "login";
  const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "Asia/Kolkata";

  function draw() {
    const error = h("div", { class: "error-text", role: "alert" });
    const submit = h("button", { class: "btn", type: "submit", style: "width:100%" }, mode === "login" ? "Sign in" : "Create my account");
    const form = h("form", { novalidate: true, onsubmit: async (e) => {
      e.preventDefault();
      error.textContent = "";
      const data = Object.fromEntries(new FormData(form));
      submit.disabled = true;
      try {
        if (mode === "login") await api.login({ email: data.email, password: data.password });
        else await api.register({ email: data.email, password: data.password, display_name: data.name, timezone: tz });
        await onSuccess();
      } catch (err) {
        error.textContent = err.message;
        submit.disabled = false;
      }
    } },
      mode === "register" && h("div", { class: "field" }, h("label", { for: "name" }, "What should we call you?"), h("input", { id: "name", name: "name", autocomplete: "nickname", required: true, maxlength: 100 })),
      h("div", { class: "field" }, h("label", { for: "email" }, "Email"), h("input", { id: "email", name: "email", type: "email", autocomplete: "email", required: true })),
      h("div", { class: "field" }, h("label", { for: "password" }, "Password"),
        h("input", { id: "password", name: "password", type: "password", autocomplete: mode === "login" ? "current-password" : "new-password", required: true }),
        mode === "register" && h("div", { class: "hint" }, "At least 12 characters. A few random words works well.")),
      error, submit);

    put(clear(root), h("div", { class: "auth" }, h("div", { class: "card auth-card" },
      h("div", { class: "logo", "aria-hidden": "true" }, "🌸"),
      h("h1", { style: "text-align:center" }, "FlowSaathi"),
      h("p", { class: "muted", style: "text-align:center" }, "Your friendly guide to periods, moods and cycle health."),
      !ctx.status?.assistant?.configured && h("div", { class: "banner info small" }, "The AI chat isn’t switched on for this server yet, but tracking works."),
      h("div", { class: "tabs", role: "tablist" },
        h("button", { class: mode === "login" ? "on" : "", role: "tab", "aria-selected": String(mode === "login"), onclick: () => { mode = "login"; draw(); } }, "Sign in"),
        h("button", { class: mode === "register" ? "on" : "", role: "tab", "aria-selected": String(mode === "register"), onclick: () => { mode = "register"; draw(); } }, "New here")),
      form,
      h("p", { class: "hint", style: "margin-top:1rem" }, (ctx.status?.encryption_at_rest ? "🔒 Your messages and notes are encrypted when stored. " : "") + "You can export or delete everything any time from Profile."),
      h("p", { class: "hint" }, "FlowSaathi gives general health information, not medical advice or diagnosis."))));
    form.querySelector("input")?.focus();
  }
  draw();
}
