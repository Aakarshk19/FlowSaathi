// Minimal, safe Markdown subset for assistant replies. Produces plain data (no HTML strings), so
// model output can never inject markup: the view turns tokens into DOM text nodes.
export function parseInline(text) {
  const tokens = [];
  const pattern = /(\*\*[^*]+\*\*|\[\d+\])/g;
  let last = 0, match;
  while ((match = pattern.exec(text))) {
    if (match.index > last) tokens.push({ t: "text", v: text.slice(last, match.index) });
    const raw = match[0];
    tokens.push(raw.startsWith("**") ? { t: "b", v: raw.slice(2, -2) } : { t: "cite", v: raw.slice(1, -1) });
    last = match.index + raw.length;
  }
  if (last < text.length) tokens.push({ t: "text", v: text.slice(last) });
  return tokens;
}

export function parseBlocks(text) {
  const blocks = [];
  let list = null;
  for (const line of text.replace(/\r/g, "").split("\n")) {
    const bullet = line.match(/^\s*(?:[-*•]|\d+[.)])\s+(.*)$/);
    if (bullet) {
      if (!list) blocks.push((list = { type: "ul", items: [] }));
      list.items.push(parseInline(bullet[1]));
    } else if (line.trim() === "") {
      list = null;
    } else {
      list = null;
      const heading = line.match(/^#{1,4}\s+(.*)$/);
      blocks.push({ type: "p", inline: parseInline(heading ? heading[1] : line), strong: !!heading });
    }
  }
  return blocks;
}
