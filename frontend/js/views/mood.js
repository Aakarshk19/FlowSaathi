import { api } from "../api.js";
import { MOODS, PHASES, clear, fmtDate, h, iso, moodEmoji, moodPicker, segmented, toast, put } from "../ui.js";

export async function renderMood(page) {
  const today = iso(new Date());
  const start = new Date(); start.setDate(start.getDate() - 29);
  const [moods, insights] = await Promise.all([api.moods(iso(start), today), api.moodInsights(90)]);
  const byDate = new Map(moods.map((m) => [m.date, m]));
  const current = byDate.get(today);
  let mood = current?.mood ?? null, intensity = current?.mood_intensity ?? null;

  const strip = h("div", { class: "mood-strip" });
  for (let i = 29; i >= 0; i--) {
    const d = new Date(); d.setDate(d.getDate() - i);
    const key = iso(d), m = byDate.get(key);
    put(strip, h("span", { title: `${fmtDate(key)}${m ? ": " + m.mood : ""}`, style: m ? "" : "opacity:.35" }, m ? moodEmoji(m.mood) : "·"));
  }

  const phaseRows = Object.entries(insights.by_phase).map(([phase, v]) => h("div", { class: "list-item" },
    h("div", { class: "row between" }, h("b", {}, PHASES[phase].label), h("span", { class: "muted small" }, v.entries ? `${v.entries} entr${v.entries === 1 ? "y" : "ies"}` : "no entries yet")),
    v.entries ? h("div", { class: "chips", style: "margin-top:.3rem" }, Object.entries(v.moods).map(([name, n]) => h("span", { class: `pill ${name === v.top_mood ? "pink" : ""}` }, `${moodEmoji(name)} ${name} × ${n}`))) : null));

  const overallMax = Math.max(1, ...Object.values(insights.overall));
  const bars = Object.entries(insights.overall).map(([name, n]) => h("div", { class: "bar-row" }, h("span", {}, `${moodEmoji(name)} ${name}`), h("div", { class: "bar" }, h("span", { style: `width:${(n / overallMax) * 100}%` })), h("span", {}, n)));

  put(clear(page), h("div", { class: "page-head" }, h("h1", {}, "Mood tracker")),
    h("div", { class: "grid two" },
      h("section", { class: "card stack" }, h("h2", {}, "How are you today?"), moodPicker(mood, (v) => (mood = v)),
        h("div", {}, h("label", {}, "How strong is it?"), segmented(["1", "2", "3", "4", "5"], intensity ? String(intensity) : null, (v) => (intensity = v ? Number(v) : null), "Intensity")),
        h("button", { class: "btn", onclick: async () => { if (!mood) return toast("Pick a mood first 💜"); try { await api.saveMood(today, { mood, mood_intensity: intensity }); toast("Mood saved ✓", "success"); } catch (e) { toast(e.message, "error"); } } }, "Save today’s mood")),
      h("section", { class: "card" }, h("h2", {}, "Last 30 days"), strip, h("p", { class: "hint", style: "margin-top:.6rem" }, "To log an earlier day, use the Calendar."))),
    h("section", { class: "card", style: "margin-top:1rem" }, h("h2", {}, "Moods across your cycle"),
      insights.total_entries ? [h("div", { class: "list" }, phaseRows), h("h3", { style: "margin-top:1rem" }, "Overall (last 90 days)"), bars] : h("p", { class: "muted" }, "Log a few moods and log your periods, and patterns by cycle phase will appear here."),
      h("p", { class: "hint" }, insights.note)));
}
