// Run with: node frontend/tests/units.test.mjs   (no dependencies)
import assert from "node:assert/strict";
import { parseSSE } from "../js/api.js";
import { parseBlocks, parseInline } from "../js/markdown.js";

// SSE: complete events are parsed, a partial trailing event is kept for the next chunk
let [events, rest] = parseSSE('event: meta\ndata: {"a":1}\n\nevent: delta\ndata: {"content":"Hi"}\n\nevent: del');
assert.deepEqual(events, [{ event: "meta", data: { a: 1 } }, { event: "delta", data: { content: "Hi" } }]);
assert.equal(rest, "event: del");
[events, rest] = parseSSE(rest + 'ta\ndata: {"content":" there"}\n\n');
assert.deepEqual(events, [{ event: "delta", data: { content: " there" } }]);
[events] = parseSSE("event: x\ndata: not-json\n\n");
assert.equal(events.length, 0, "malformed events are ignored, not thrown");

// Markdown: bold, citations, bullets; HTML is never interpreted (stays plain text tokens)
assert.deepEqual(parseInline("A **b** [1]."), [{ t: "text", v: "A " }, { t: "b", v: "b" }, { t: "text", v: " " }, { t: "cite", v: "1" }, { t: "text", v: "." }]);
const blocks = parseBlocks("Intro\n\n- one\n- two **x**\n\n<img src=x onerror=alert(1)>");
assert.equal(blocks[1].type, "ul");
assert.equal(blocks[1].items.length, 2);
assert.deepEqual(blocks[2].inline, [{ t: "text", v: "<img src=x onerror=alert(1)>" }]);
console.log("frontend unit tests passed");
