// The compiler supplies the socket types. Keep feedback loops out of the editor.
export function dependencies(graph, ports, root = graph.output) {
  const seen = new Set();
  function visit(id) {
    if (seen.has(id)) return;
    seen.add(id);
    const node = graph.nodes.find((item) => item.id === id);
    for (const key of Object.keys(ports[node.op][1])) visit(node[key]);
  }
  visit(root);
  return seen;
}

export function candidates(graph, ports, target, kind) {
  return graph.nodes
    .filter((node) =>
      ports[node.op][0] === kind &&
      (!target || !dependencies(graph, ports, node.id).has(target)),
    )
    .map((node) => node.id);
}

export function connect(graph, ports, target, key, source) {
  const node = target ? graph.nodes.find((n) => n.id === target) : graph;
  const kind = target ? ports[node.op][1][key] : "shader";
  if (!candidates(graph, ports, target, kind).includes(source))
    throw Error("Incompatible material link");
  node[key] = source;
  const active = dependencies(graph, ports);
  graph.nodes = graph.nodes.filter((n) => active.has(n.id));
}

export function activeMaterials(design) {
  return new Set([
    ...Object.values(design.bindings),
    ...design.layers.map((layer) => layer.material),
  ]);
}

export function designSummary(design) {
  const count = (n, title) => n + " " + title + (n === 1 ? "" : "s");
  return [count(activeMaterials(design).size, "material"), count(design.layers.length, "layer")].join(" · ");
}
