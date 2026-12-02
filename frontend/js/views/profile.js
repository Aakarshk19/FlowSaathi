import { api } from "../api.js";
import { clear, h, toast, put } from "../ui.js";

export async function renderProfile(page, ctx) {
  const user = await api.me();
  ctx.user = user;
  const prefs = await api.notificationPrefs();
  const field = (label, input, hint) => h("div", { class: "field" }, h("label", {}, label), input, hint && h("div", { class: "hint" }, hint));
  const name = h("input", { value: user.display_name, maxlength: 100 });
  const tz = h("input", { value: user.timezone, list: "tzs" });
  const cl = h("input", { type: "number", min: 21, max: 45, value: user.cycle_length_default });
  const pl = h("input", { type: "number", min: 1, max: 10, value: user.period_length_default });
  const personalize = h("input", { type: "checkbox", id: "pz" }); personalize.checked = user.personalize_chat;

  const profileCard = h("section", { class: "card" }, h("h2", {}, "Your profile"),
    h("datalist", { id: "tzs" }, ["Asia/Kolkata", "Asia/Dubai", "Europe/London", "America/New_York", "America/Los_Angeles", "Australia/Sydney"].map((z) => h("option", { value: z }))),
    field("Name", name), field("Email", h("input", { value: user.email, disabled: true })), field("Time zone", tz, "Used to decide what ‘today’ means for you."),
    h("div", { class: "grid two" }, field("Typical cycle length (days)", cl, "Used until you’ve logged a few periods."), field("Typical period length (days)", pl)),
    h("div", { class: "field switch" }, personalize, h("label", { for: "pz", style: "font-weight:400" }, h("b", {}, "Personalised answers"), h("div", { class: "hint" }, "Let Saathi use a short summary of your cycle day, predicted dates, moods and symptoms (never your notes, name or email) when answering. This summary is sent to the AI provider with your question. Turn off to keep it private."))),
    h("button", { class: "btn", onclick: async () => {
      try { ctx.user = await api.updateProfile({ display_name: name.value.trim(), timezone: tz.value.trim(), cycle_length_default: Number(cl.value), period_length_default: Number(pl.value), personalize_chat: personalize.checked }); toast("Profile saved ✓", "success"); } catch (e) { toast(e.message, "error"); }
    } }, "Save profile"));

  const checks = {};
  const pref = (key, label) => { checks[key] = h("input", { type: "checkbox", id: key }); checks[key].checked = prefs[key]; return h("div", { class: "switch field" }, checks[key], h("label", { for: key, style: "font-weight:400" }, label)); };
  const time = h("input", { type: "time", value: prefs.reminder_time });
  const notifCard = h("section", { class: "card" }, h("h2", {}, "Reminders"), pref("period_reminders", "Remind me before my period is expected"), pref("daily_check_in", "Daily mood check-in reminder"), pref("wellness_tips", "Occasional wellness tips"), field("Reminder time", time),
    h("p", { class: "hint" }, "Your choices are saved. Delivery of reminders needs e-mail (SMTP) to be configured by the administrator."),
    h("button", { class: "btn", onclick: async () => { try { await api.saveNotificationPrefs({ period_reminders: checks.period_reminders.checked, daily_check_in: checks.daily_check_in.checked, wellness_tips: checks.wellness_tips.checked, reminder_time: time.value || "09:00" }); toast("Saved ✓", "success"); } catch (e) { toast(e.message, "error"); } } }, "Save reminders"));

  const cur = h("input", { type: "password", autocomplete: "current-password" }), nw = h("input", { type: "password", autocomplete: "new-password" });
  const pwCard = h("section", { class: "card" }, h("h2", {}, "Change password"), field("Current password", cur), field("New password", nw, "At least 12 characters. Other devices will be signed out."),
    h("button", { class: "btn", onclick: async () => { try { await api.changePassword({ current_password: cur.value, new_password: nw.value }); cur.value = nw.value = ""; toast("Password changed ✓", "success"); } catch (e) { toast(e.message, "error"); } } }, "Change password"));

  const dataCard = h("section", { class: "card" }, h("h2", {}, "Your data"), h("p", { class: "muted" }, "Download everything FlowSaathi stores about you, or delete your account and all of its data permanently."),
    h("div", { class: "row" },
      h("button", { class: "btn ghost", onclick: async () => {
        const data = await api.exportData();
        const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
        const a = h("a", { href: url, download: "flowsaathi-export.json" }); put(document.body, a); a.click(); a.remove(); URL.revokeObjectURL(url);
      } }, "⬇ Export my data"),
      h("button", { class: "btn danger", onclick: async () => {
        if (prompt("This permanently deletes your account, cycles, moods and chats.\nType DELETE to confirm.") !== "DELETE") return;
        await api.deleteAccount(); location.hash = ""; location.reload();
      } }, "Delete my account")));

  put(clear(page), h("div", { class: "page-head" }, h("h1", {}, "Profile & settings")), h("div", { class: "grid two" }, profileCard, h("div", { class: "stack" }, notifCard, pwCard)), h("div", { style: "margin-top:1rem" }, dataCard),
    h("div", { class: "card", style: "margin-top:1rem" }, h("h2", {}, "About FlowSaathi"), h("p", { class: "muted small" }, "FlowSaathi offers general health education and tracking. It is not a medical device or a substitute for a doctor. Answers are drawn from a curated knowledge base (ACOG, NHS and similar public sources) and may be incomplete. If something feels wrong, trust your instincts and seek care.")));
}
