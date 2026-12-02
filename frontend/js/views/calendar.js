import { api } from "../api.js";
import { FLOWS, SYMPTOMS, clear, fmtLong, h, iso, moodEmoji, moodPicker, monthKey, segmented, spinner, toast, put } from "../ui.js";

export async function renderCalendar(page, ctx) {
  let view = new Date();
  view = new Date(view.getFullYear(), view.getMonth(), 1);
  let selected = null;
  const gridBox = h("div", {});
  const editorBox = h("div", {});
  const title = h("h2", { "aria-live": "polite" });

  async function drawMonth() {
    put(clear(gridBox), spinner());
    const data = await api.calendar(monthKey(view));
    title.textContent = view.toLocaleDateString(undefined, { month: "long", year: "numeric" });
    const grid = h("div", { class: "cal-grid", role: "grid", "aria-label": title.textContent });
    for (const d of ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]) put(grid, h("div", { class: "cal-dow" }, d));
    for (let i = 0; i < (view.getDay() + 6) % 7; i++) put(grid, h("div", { class: "day empty" }));
    for (const day of data.days) {
      const cls = ["day", day.period && "period", !day.period && day.predicted_period && "predicted", !day.period && !day.predicted_period && day.fertile && "fertile", day.is_today && "today", day.date === selected && "selected"].filter(Boolean).join(" ");
      const label = [fmtLong(day.date), day.period && "period day", day.predicted_period && "predicted period", day.fertile && "estimated fertile window", day.ovulation && "estimated ovulation", day.mood && `mood ${day.mood}`].filter(Boolean).join(", ");
      put(grid, h("button", { class: cls, "aria-label": label, onclick: () => { selected = day.date; drawMonth(); openEditor(day.date); } },
        h("span", {}, Number(day.date.slice(8))), day.mood && h("span", { class: "mood", "aria-hidden": "true" }, moodEmoji(day.mood)), day.ovulation && h("i", { class: "ov", title: "Estimated ovulation" }), day.has_log && !day.mood && h("i", { class: "note" })));
    }
    const s = data.summary;
    put(clear(gridBox), grid, h("div", { class: "legend" },
      h("span", {}, h("i", { class: "sw-period" }), "Period"), h("span", {}, h("i", { class: "sw-pred" }), "Predicted period"),
      h("span", {}, h("i", { class: "sw-fert" }), "Estimated fertile window"), h("span", {}, h("i", { class: "sw-ov" }), "Estimated ovulation")),
      h("p", { class: "hint" }, s.next_period ? "Predictions and fertile days are estimates from your logs, not medical advice or contraception." : "Log your first period to see predictions here."));
  }

  async function openEditor(date) {
    put(clear(editorBox), spinner());
    const log = await api.dailyLog(date);
    const future = new Date(date) > new Date(iso(new Date()) );
    const form = { flow: log.flow ?? null, mood: log.mood ?? null, mood_intensity: log.mood_intensity ?? null, note: log.note ?? "" };
    const sym = new Map((log.symptoms || []).map((s) => [s.name, s.severity]));
    const chips = h("div", { class: "chips" });
    const drawChips = () => { clear(chips); for (const name of [...new Set([...SYMPTOMS, ...sym.keys()])]) put(chips, h("button", { type: "button", class: `pill ${sym.has(name) ? "pink" : ""}`, "aria-pressed": String(sym.has(name)), style: "border:0;cursor:pointer", onclick: () => { sym.has(name) ? sym.delete(name) : sym.set(name, 3); drawChips(); } }, (sym.has(name) ? "✓ " : "") + name)); };
    drawChips();
    const note = h("textarea", { rows: 3, maxlength: 2000, placeholder: "Anything you want to remember (only you can see this)", value: form.note });
    const reload = async () => { await drawMonth(); await openEditor(date); };
    const body = future
      ? h("p", { class: "muted" }, "You can’t log a day that hasn’t happened yet.")
      : h("div", { class: "stack" },
          h("div", {}, h("label", {}, "Flow"), segmented(FLOWS, form.flow, (v) => (form.flow = v), "Flow")),
          h("div", {}, h("label", {}, "Mood"), moodPicker(form.mood, (v) => (form.mood = v))),
          h("div", {}, h("label", {}, "How strong? (1 = mild, 5 = strong)"), segmented(["1", "2", "3", "4", "5"], form.mood_intensity ? String(form.mood_intensity) : null, (v) => (form.mood_intensity = v ? Number(v) : null), "Mood intensity")),
          h("div", {}, h("label", {}, "Symptoms"), chips),
          h("div", {}, h("label", { for: "note" }, "Note"), note),
          h("div", { class: "row" },
            h("button", { class: "btn", onclick: async () => {
              try { await api.saveDailyLog(date, { flow: form.flow, mood: form.mood, mood_intensity: form.mood ? form.mood_intensity : null, note: note.value.trim() || null, symptoms: [...sym].map(([name, severity]) => ({ name, severity })) }); toast("Saved ✓", "success"); await drawMonth(); } catch (e) { toast(e.message, "error"); }
            } }, "Save day"),
            h("button", { class: "btn ghost", onclick: async () => { try { await api.addCycle({ start_date: date }); toast("Marked as the first day of a period", "success"); await reload(); } catch (e) { toast(e.message, "error"); } } }, "🩸 Period started this day"),
            log.empty ? null : h("button", { class: "btn ghost", onclick: async () => { if (confirm("Clear everything logged for this day?")) { await api.deleteDailyLog(date); await reload(); } } }, "Clear day")));
    put(clear(editorBox), h("section", { class: "card" }, h("h2", {}, fmtLong(date)), body));
  }

  const nav = (delta) => () => { view = new Date(view.getFullYear(), view.getMonth() + delta, 1); drawMonth(); };
  put(clear(page), h("div", { class: "page-head" }, h("h1", {}, "Calendar")),
    h("div", { class: "grid two" },
      h("section", { class: "card" }, h("div", { class: "cal-head" }, h("button", { class: "btn ghost small", "aria-label": "Previous month", onclick: nav(-1) }, "‹"), title, h("button", { class: "btn ghost small", "aria-label": "Next month", onclick: nav(1) }, "›")), gridBox),
      editorBox));
  put(clear(editorBox), h("section", { class: "card" }, h("h2", {}, "Log a day"), h("p", { class: "muted" }, "Pick a day on the calendar to log flow, mood and symptoms.")));
  await drawMonth();
}
