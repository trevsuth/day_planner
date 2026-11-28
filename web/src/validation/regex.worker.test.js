import assert from "node:assert/strict";
import test from "node:test";

const replies = [];
globalThis.self = { postMessage: (reply) => replies.push(reply) };
await import("./regex.worker.js");

function match(pattern, source, flags = "") {
  self.onmessage({ data: { pattern, source, flags } });
  assert.equal(replies.length, 1);
  return replies.pop();
}

test("reports named and optional capture offsets", () => {
  const result = match("(?<first>a)(b)?", "AB A", "i");
  assert.deepEqual({ ...result.group_names }, { first: 1 });
  assert.deepEqual(result.matches, [
    { start: 0, end: 2, groups: [{ start: 0, end: 1 }, { start: 1, end: 2 }] },
    { start: 3, end: 4, groups: [{ start: 3, end: 4 }, null] },
  ]);
  assert.equal(result.truncated, false);
});

test("caps results and reports invalid expressions and flags", () => {
  const result = match("a", "a".repeat(201));
  assert.equal(result.matches.length, 200);
  assert.equal(result.matches.at(-1).end, 200);
  assert.equal(result.truncated, true);
  assert.match(match("(", "").diagnostic.message, /regular expression/i);
  assert.match(match("a", "a", "gg").diagnostic.message, /only appear once/);
  assert.match(match("(a)".repeat(65), "a".repeat(65)).diagnostic.message, /64 capture groups/);
});
