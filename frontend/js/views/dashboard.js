import { api } from "../api.js";
import { PHASES, clear, fmtDate, h, iso, moodEmoji, moodPicker, toast, put } from "../ui.js";

export async function renderDashboard(page, ctx) {
  const d = await api.dashboard();
  const p = d.prediction;
  const reload = () => ctx.navigate("/") || window.dispatchEvent(new HashChangeEvent("hashchange"));
  const today = d.today;

  async function startPeriod() {
    try { await api.addCycle({ start_date: today }); toast("Period start saved 🌸", "success"); reload(); } catch (e) { toast(e.message, "error"); }
  }
  async function endPeriod() {
    try { await api.updateCycle(d.latest_cycle.id, { end_date: today }); toast("Period end saved", "success"); reload(); } catch (e) { toast(e.message, "error"); }
  }

  // ----- hero card -----
  const hero = h("section", { class: "card hero", "aria-label": "Cycle summary" });
  if (d.latest_cycle?.ongoing) {
    const day = Math.round((new Date(today) - new Date(d.latest_cycle.start_date)) / 86400000) + 1;
    put(hero, h("div", { class: "muted" }, "Your period"), h("div", { class: "big" }, `Day ${day}`), h("p", { class: "muted" }, `Started ${fmtDate(d.latest_cycle.start_date)}. Be kind to yourself today.`),
      h("button", { class: "btn light", onclick: endPeriod }, "My period ended today"));
  } else if (p.next_period) {
    const n = d.days_until_next_period;
    const headline = n > 0 ? `${n} day${n === 1 ? "" : "s"}` : n === 0 ? "Today" : `${-n} day${n === -1 ? "" : "s"} late`;
    put(hero, h("div", { class: "muted" }, n >= 0 ? "Next period expected in" : "Your period is"), h("div", { class: "big" }, headline),
      h("p", { class: "muted" }, `Around ${fmtDate(p.next_period, { weekday: "short", day: "numeric", month: "short" })}${p.variation_days ? ` (± ${p.variation_days} days)` : ""} · estimate`),
      h("div", { class: "row" }, h("button", { class: "btn light", onclick: startPeriod }, "🩸 My period started today")));
    if (n < -7) put(hero, h("p", { class: "small", style: "margin-top:.6rem" }, "Late periods have many possible causes. If you’re worried or could be pregnant, a doctor or pharmacist can help."));
  } else {
    const date = h("input", { type: "date", max: today, value: today });
    put(hero, h("div", { class: "big", style: "font-size:1.5rem" }, `Welcome, ${d.display_name} 🌸`), h("p", { class: "muted" }, "Tell us the first day of your last period to see your first estimate."),
      h("div", { class: "row" }, h("div", { style: "max-width:200px" }, date), h("button", { class: "btn light", onclick: async () => { try { await api.addCycle({ start_date: date.value }); reload(); } catch (e) { toast(e.message, "error"); } } }, "Save")));
  }
  if (p.confidence && p.basis) put(hero, h("div", { class: "small muted", style: "margin-top:.8rem" }, `Estimate confidence ${p.confidence}% · `, p.basis === "defaults" ? "based on your typical cycle length" : `from ${p.cycles_used} recent cycle${p.cycles_used === 1 ? "" : "s"}`), h("div", { class: "confidence" }, h("span", { style: `width:${p.confidence}%` })));

  // ----- phase card -----
  const phase = d.phase && PHASES[d.phase];
  const phaseCard = h("section", { class: "card" }, h("h2", {}, "Today in your cycle"),
    phase ? [h("div", { class: "row" }, h("span", { class: "pill pink" }, `Day ${d.cycle_day}`), h("span", { class: "pill" }, phase.label), d.is_fertile_estimate && h("span", { class: "pill" }, "Estimated fertile window")), h("p", { style: "margin-top:.6rem" }, phase.text), h("p", { class: "hint" }, "Phases are estimated from your logs. Predictions aren’t reliable for avoiding pregnancy.")]
      : h("p", { class: "muted" }, "Log your period start dates and we’ll show your cycle day and phase here."));

  // ----- mood check-in -----
  const saved = h("span", { class: "hint" }, d.today_log?.mood ? "Saved for today" : "");
  const checkin = h("section", { class: "card" }, h("h2", {}, "How are you feeling today?"),
    moodPicker(d.today_log?.mood, async (mood) => { try { await api.saveMood(today, { mood }); saved.textContent = "Saved for today ✓"; } catch (e) { toast(e.message, "error"); } }), saved);

  const recent = h("div", { class: "mood-strip" }, d.recent_moods.length ? d.recent_moods.map((m) => h("span", { title: `${fmtDate(m.date)}: ${m.mood}` }, moodEmoji(m.mood))) : h("span", { class: "muted", style: "width:auto;background:none;font-size:.9rem" }, "No moods logged in the last two weeks."));
  const cta = h("section", { class: "card" }, h("h2", {}, "Questions about your body?"), h("p", { class: "muted" }, "Ask Saathi about cramps, irregular periods, PMS and more. Answers come from trusted health sources."), h("a", { class: "btn", href: "#/chat" }, "Chat with Saathi 💬"));

  put(clear(page), h("div", { class: "page-head" }, h("h1", {}, "Hi, " + d.display_name)),
    h("div", { class: "grid two" }, hero, phaseCard), h("div", { class: "grid two", style: "margin-top:1rem" }, checkin, h("section", { class: "card" }, h("h2", {}, "Recent moods"), recent, d.recorded_cycles ? h("p", { class: "hint", style: "margin-top:.8rem" }, `${d.recorded_cycles} period${d.recorded_cycles === 1 ? "" : "s"} logged`) : null)), h("div", { style: "margin-top:1rem" }, cta));
}
