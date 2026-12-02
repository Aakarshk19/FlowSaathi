import { api } from "../api.js";
import { clear, fmtDate, h, iso, toast, put } from "../ui.js";

export async function renderCycle(page, ctx) {
  const [p, cycles] = await Promise.all([api.prediction(), api.cycles()]);
  const today = iso(new Date());
  const reload = () => { window.dispatchEvent(new HashChangeEvent("hashchange")); };
  const stat = (value, label) => h("div", {}, h("b", {}, value), h("span", {}, label));

  const predCard = h("section", { class: "card" }, h("h2", {}, "Your next period"));
  if (!p.next_period) put(predCard, h("p", { class: "muted" }, p.reason));
  else {
    put(predCard, 
      h("div", { class: "stat" },
        stat(fmtDate(p.next_period, { weekday: "short", day: "numeric", month: "short" }), p.variation_days ? `expected (± ${p.variation_days} days)` : "expected"),
        stat(`${p.confidence}%`, "estimate confidence"),
        stat(p.average_cycle_length ? `${p.average_cycle_length} days` : `${ctx.user.cycle_length_default} days`, p.average_cycle_length ? "average cycle" : "typical cycle (setting)"),
        stat(`${Math.round(p.average_period_length)} days`, "period length"),
        stat(fmtDate(p.ovulation_date), "estimated ovulation"),
        stat(`${fmtDate(p.fertile_window_start)} – ${fmtDate(p.fertile_window_end)}`, "estimated fertile window")),
      h("p", { class: "hint", style: "margin-top:.8rem" }, p.reason),
      p.upcoming_periods.length > 1 && h("p", { class: "small" }, "Following periods (estimates): ", p.upcoming_periods.slice(1).map((d) => fmtDate(d)).join(", ")),
      p.days_late > 0 && h("div", { class: "banner" }, `Your period is ${p.days_late} day${p.days_late === 1 ? "" : "s"} later than estimated. Late periods are common and have many causes (stress, illness, pregnancy and more). If you might be pregnant, take a test; if more than 3 months pass without a period, please see a doctor.`),
      p.is_irregular && h("div", { class: "banner" }, "Your logged cycles vary a lot or fall outside the usual range, so estimates are less reliable. Irregular cycles are common in the first years of periods; if it worries you, a doctor can help. Bring this log with you."),
      h("p", { class: "hint" }, "Fertile-window and ovulation dates are estimates and are not reliable for preventing pregnancy."));
  }

  const startInput = h("input", { type: "date", max: today, value: today, id: "ps" });
  const endInput = h("input", { type: "date", max: today, id: "pe" });
  const addCard = h("section", { class: "card" }, h("h2", {}, "Log a period"),
    h("div", { class: "grid two" }, h("div", {}, h("label", { for: "ps" }, "First day"), startInput), h("div", {}, h("label", { for: "pe" }, "Last day (optional)"), endInput)),
    h("button", { class: "btn", style: "margin-top:.8rem", onclick: async () => { try { await api.addCycle({ start_date: startInput.value, end_date: endInput.value || null }); toast("Period saved 🌸", "success"); reload(); } catch (e) { toast(e.message, "error"); } } }, "Save period"));

  const rows = cycles.map((c) => h("div", { class: "row between" },
    h("div", {}, h("b", {}, fmtDate(c.start_date, { day: "numeric", month: "short", year: "numeric" })), h("div", { class: "muted small" }, [c.period_length ? `${c.period_length} days bleeding` : "end date not set", c.cycle_length ? `cycle ${c.cycle_length} days` : null].filter(Boolean).join(" · "))),
    h("div", { class: "row" },
      !c.end_date && h("button", { class: "btn ghost small", onclick: async () => { const end = prompt("Last day of this period (YYYY-MM-DD)", today); if (!end) return; try { await api.updateCycle(c.id, { end_date: end }); reload(); } catch (e) { toast(e.message, "error"); } } }, "Set end"),
      h("button", { class: "icon-btn", "aria-label": `Delete period starting ${c.start_date}`, onclick: async () => { if (confirm("Delete this period?")) { await api.deleteCycle(c.id); reload(); } } }, "🗑️"))));

  put(clear(page), h("div", { class: "page-head" }, h("h1", {}, "Cycle & predictions")), h("div", { class: "grid two" }, predCard, addCard),
    h("section", { class: "card", style: "margin-top:1rem" }, h("h2", {}, "Your period history"), cycles.length ? h("div", { class: "list" }, rows) : h("p", { class: "muted" }, "Nothing logged yet."),
      h("p", { class: "hint" }, "Tip: showing this history to a doctor helps them understand your cycle. See a doctor if you have no period by 15, gaps over 3 months, periods over 7 days, very heavy bleeding or severe pain.")));
}
