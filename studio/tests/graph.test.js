import { test } from "node:test";
import assert from "node:assert/strict";
import { candidates, connect, designSummary } from "../src/graph.js";

const ports = {
  source: ["color", {}],
  color: ["color", {}],
  noise: ["factor", {}],
  mix: ["color", { a: "color", b: "color", factor: "factor" }],
  principled: ["shader", { color: "color" }],
};

function material() {
  return {
    output: "finish",
    nodes: [
      { id: "finish", op: "principled", color: "edge" },
      { id: "base", op: "source" },
      { id: "noise", op: "noise" },
      { id: "tint", op: "color", color: "#99BB43" },
      { id: "edge", op: "mix", a: "base", b: "tint", factor: "noise" },
    ],
  };
}

test("only compatible upstream and independent outputs can be connected", () => {
  const graph = material();
  assert.deepEqual(candidates(graph, ports, "edge", "color"), ["base", "tint"]);
  assert.throws(() => connect(graph, ports, "edge", "a", "edge"));
  assert.throws(() => connect(graph, ports, "finish", "color", "noise"));
  assert.deepEqual(graph, material());
});

test("rewiring removes unreachable nodes and preserves shared dependencies", () => {
  const graph = material();
  connect(graph, ports, "edge", "a", "tint");
  assert.deepEqual(graph.nodes.map((n) => n.id), ["finish", "noise", "tint", "edge"]);
  connect(graph, ports, "finish", "color", "tint");
  assert.deepEqual(graph.nodes.map((n) => n.id), ["finish", "tint"]);
});

test("summary counts only active materials, including shared layer bindings", () => {
  const design = { bindings: { subject: "a", details: "a" }, layers: [{material: "a"}] };
  assert.equal(designSummary(design), "1 material · 1 layer");
  design.layers.push({material: "b"});
  assert.equal(designSummary(design), "2 materials · 2 layers");
});
