import assert from "node:assert/strict";
import test from "node:test";

import { createNode } from "./graphOps.ts";
import { getSearchFacets, searchNodes } from "./search.ts";

const runbook = createNode({ title: "Backup runbook", labels: ["Ops"], tags: ["restore"] });
const audit = createNode({ title: "Audit", labels: ["Ops"], tags: ["backup"] });
const example = createNode({ title: "Examples", labels: ["Docs"], tags: ["backup"] });
audit.content.markdown = "Review backup records";
example.content.type = "example";
const document = { nodes: [audit, example, runbook] };

test("ranks title matches ahead of article and tag matches", () => {
  const results = searchNodes(document, "  BACKUP ");
  assert.deepEqual(results.map(({ node }) => node.title), ["Backup runbook", "Audit", "Examples"]);
  assert.deepEqual(results.map(({ matchedFields }) => matchedFields), [["title"], ["tags", "article"], ["tags"]]);
  assert.deepEqual(searchNodes(document, "no match"), []);
  assert.deepEqual(searchNodes(document, " "), []);
});

test("deduplicates facets and combines all active search filters", () => {
  assert.deepEqual(getSearchFacets(document), {
    labels: ["Docs", "Ops"],
    tags: ["backup", "restore"],
    contentTypes: ["article", "example"],
  });
  const filters = { labels: ["Ops"], tags: ["backup"], contentTypes: ["article"] };
  const results = searchNodes(document, "", filters);
  assert.equal(results.length, 1);
  assert.equal(results[0].node, audit);
  assert.deepEqual(results[0].matchedFields, ["filters"]);
  assert.deepEqual(searchNodes(document, "backup", filters).map(({ node }) => node), [audit]);
  assert.deepEqual(searchNodes(document, "restore", filters), []);
});
