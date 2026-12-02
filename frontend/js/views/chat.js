import { api, streamMessage } from "../api.js";
import { clear, h, toast, put } from "../ui.js";
import { parseBlocks } from "../markdown.js";

const SUGGESTIONS = [
  "How long should a normal period last?",
  "Why do I get cramps and what can help?",
  "What happens in each phase of my cycle?",
  "When should I see a doctor about my period?",
];

function inline(tokens) {
  return tokens.map((t) => (t.t === "b" ? h("strong", {}, t.v) : t.t === "cite" ? h("sup", { class: "cite" }, t.v) : t.v));
}
function renderText(text) {
  return parseBlocks(text).map((b) => (b.type === "ul" ? h("ul", {}, b.items.map((i) => h("li", {}, inline(i)))) : h("p", {}, b.strong ? h("strong", {}, inline(b.inline)) : inline(b.inline))));
}
function sourcesBlock(sources) {
  if (!sources?.length) return null;
  return h("div", { class: "sources" }, h("b", {}, "Sources"),
    sources.map((s) => h("a", { href: s.url, target: "_blank", rel: "noopener noreferrer" }, `[${s.n}] ${s.name}: ${s.title}`)));
}

export async function renderChat(page, ctx) {
  let conversations = await api.conversations();
  let activeId = null;
  let busy = false;

  const messagesEl = h("div", { class: "messages", role: "log", "aria-live": "polite" });
  const historyEl = h("aside", { class: "history", "aria-label": "Chat history" });
  const input = h("textarea", { rows: 1, maxlength: 4000, placeholder: "Ask me anything about periods or your cycle…", "aria-label": "Your message" });
  const sendBtn = h("button", { class: "btn", type: "button" }, "Send");
  const scroll = () => { messagesEl.scrollTop = messagesEl.scrollHeight; };

  function drawHistory() {
    put(clear(historyEl), h("button", { class: "btn small", onclick: () => { activeId = null; historyEl.classList.remove("open"); drawHistory(); drawEmpty(); } }, "＋ New chat"),
      !conversations.length && h("p", { class: "hint" }, "Your past chats will appear here."),
      conversations.map((c) => h("div", { class: `conv ${c.id === activeId ? "active" : ""}` },
        h("button", { class: "t", title: c.title, onclick: () => open(c.id) }, c.title),
        h("button", { class: "icon-btn", "aria-label": "Rename chat", onclick: async () => { const t = prompt("Rename chat", c.title); if (t?.trim()) { await api.renameConversation(c.id, t.trim()); await refreshList(); } } }, "✎"),
        h("button", { class: "icon-btn", "aria-label": "Delete chat", onclick: async () => { if (!confirm("Delete this conversation?")) return; await api.deleteConversation(c.id); if (activeId === c.id) { activeId = null; drawEmpty(); } await refreshList(); } }, "🗑"))),
      h("p", { class: "hint", style: "margin-top:auto" }, ctx.status?.encryption_at_rest ? "Chats are stored encrypted and only you can see them." : "Only you can see your chats."));
  }
  async function refreshList() { conversations = await api.conversations(); drawHistory(); }

  function bubble(role, text, sources, kind) {
    const el = h("div", { class: `msg ${role}${kind ? " " + kind : ""}` });
    if (role === "user") el.textContent = text;
    else { put(el, ...renderText(text)); const s = sourcesBlock(sources); if (s) put(el, s); }
    return el;
  }
  function drawEmpty() {
    put(clear(messagesEl), h("div", { class: "empty-chat" },
      h("div", { style: "font-size:2.5rem" }, "🌸"), h("h2", {}, `Hi ${ctx.user.display_name}, I’m Saathi`),
      h("p", { class: "muted" }, "I can explain periods, cycles and common symptoms in simple words. I’m not a doctor, so I can’t diagnose, but I’ll tell you when it’s worth getting checked."),
      !ctx.status?.assistant?.configured && h("div", { class: "banner" }, "The AI assistant isn’t configured on this server yet (an administrator needs to add an LLM API key). Chat is unavailable until then; the rest of the app works."),
      h("div", { class: "suggestions" }, SUGGESTIONS.map((s) => h("button", { class: "btn ghost small", onclick: () => send(s) }, s)))));
  }
  async function open(id) {
    activeId = id; historyEl.classList.remove("open"); drawHistory();
    put(clear(messagesEl), h("div", { class: "loading" }, "Loading…"));
    const detail = await api.conversation(id);
    clear(messagesEl);
    for (const m of detail.messages) put(messagesEl, bubble(m.role, m.content, m.sources, m.role === "assistant" && /^(What you describe can be serious|I'm really glad you told me)/.test(m.content) ? "safety" : ""));
    scroll();
  }

  async function send(text) {
    text = (text ?? input.value).trim();
    if (!text || busy) return;
    busy = true; sendBtn.disabled = true; input.value = ""; input.style.height = "auto";
    try {
      if (!activeId) { activeId = (await api.createConversation()).id; }
      if (messagesEl.querySelector(".empty-chat")) clear(messagesEl);
      put(messagesEl, bubble("user", text));
      const reply = h("div", { class: "msg assistant" }, h("span", { class: "typing" }, "Saathi is thinking…"));
      put(messagesEl, reply); scroll();
      let answer = "", sources = null, kind = "";
      const paint = () => { put(clear(reply), ...renderText(answer)); const s = sourcesBlock(sources); if (s) put(reply, s); reply.className = `msg assistant ${kind}`; scroll(); };
      await streamMessage(activeId, text, {
        sources: (d) => { sources = d.sources; },
        delta: (d) => { answer += d.content; paint(); },
        safety: (d) => { answer = d.content; kind = "safety"; paint(); },
        error: (d) => { answer = d.content; kind = "error"; paint(); },
      });
      if (!answer) { answer = "I didn’t get a reply. Please try again."; kind = "error"; paint(); }
      await refreshList();
    } catch (e) {
      toast(e.message, "error");
    } finally {
      busy = false; sendBtn.disabled = false; input.focus();
    }
  }

  sendBtn.addEventListener("click", () => send());
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } });
  input.addEventListener("input", () => { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 140) + "px"; });

  put(clear(page), h("div", { class: "chat-layout" }, historyEl,
    h("section", { class: "chat" },
      h("div", { class: "row between", style: "padding:.6rem .9rem;border-bottom:1px solid var(--line)" }, h("b", {}, "💬 Ask Saathi"), h("button", { class: "btn ghost small mobile-only", onclick: () => historyEl.classList.toggle("open") }, "History")),
      messagesEl,
      h("div", { class: "composer" }, input, sendBtn),
      h("p", { class: "disclaimer", style: "margin:0;padding:0 .8rem .6rem" }, "Saathi shares general information, not medical advice. In an emergency call your local emergency number."))));
  drawHistory(); drawEmpty();
}
