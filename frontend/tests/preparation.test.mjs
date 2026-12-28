import assert from "node:assert/strict";
import { test } from "node:test";
import { readFileSync } from "node:fs";

// Only the pure price parser: the rest of the module needs the bundler.
const source = readFileSync(new URL("../src/lib/preparation.js", import.meta.url), "utf8");
const body = source.match(/export function parsePrice\(text\) \{([\s\S]*?)\n\}/)[1];
const parsePrice = new Function("text", body);

test("prices accept a comma or a point, and nothing vague", () => {
  assert.equal(parsePrice("25"), 2500);
  assert.equal(parsePrice("24,90"), 2490);
  assert.equal(parsePrice(" 1 024.9 € "), 102490);
  assert.equal(parsePrice(""), null);
  for (const bad of ["abc", "-5", "1,2,3", "1.234,50"]) assert.ok(Number.isNaN(parsePrice(bad)), bad);
});
