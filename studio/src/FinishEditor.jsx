import { useState } from "react";
import { Button } from "@radix-ui/themes";
import { Plus, ChevronRight, Trash2 } from "lucide-react";
import { Field, SelectField } from "./controls";
import { Slider } from "./ReferenceField";
import { addFinish, unique } from "./LayerEditor";
import { pretty, resolved } from "./api";
import { activeMaterials, candidates, connect } from "./graph";

function Tint({ label, value, change }) {
  return (
    <label className="lab-tint">
      <input type="color" aria-label={label} value={value} onChange={(e) => change(e.target.value)} />
      <span>{label}</span><code>{value.toUpperCase()}</code>
    </label>
  );
}

function extendGraph(graph, effect) {
  const nodes = graph.nodes;
  function append(op, params) {
    const id = unique(op, nodes);
    nodes.push({ id, op, ...params });
    return id;
  }
  const surface = nodes.find((n) => n.op === "principled" || n.op === "emission");
  const factor = effect === "grain" || effect === "ramp" ? append("noise", { scale: 13, detail: 3 })
    : append("facing", { blend: .3 });
  if (effect === "glow") {
    const color = append("color", { color: "#ee9560" });
    const emission = append("emission", { color, strength: .9 });
    graph.output = append("mix_shader", { a: graph.output, b: emission, factor });
  } else {
    const b = effect === "ramp"
      ? append("ramp", { factor, low: "#33798e", high: "#d1f4e6" })
      : append("color", { color: effect === "grain" ? "#709f98" : "#afe3da" });
    surface.color = append("mix", { a: surface.color, b, factor });
  }
}

const numeric = {
  roughness: [0, 1], metallic: [0, 1], coat: [0, 1], opacity: [.01, 1],
  blend: [0, 1], scale: [.1, 150, .1], detail: [0, 8, .1], strength: [.01, 5],
};
const title = (key) => pretty(key).replace(/^./, (c) => c.toUpperCase());

function bind(design, slot, value) {
  if (slot.startsWith("layer.")) design.layers[Number(slot.slice(6))].material = value;
  else if (value === "-") delete design.bindings[slot];
  else design.bindings[slot] = value;
}

function LinkEditor({ graph, ports, node, update }) {
  const id = node?.id;
  const inputs = node ? ports[node.op][1] : { output: "shader" };
  const links = Object.entries(inputs).map(([key, kind]) => ({
    key, choices: candidates(graph, ports, id, kind),
  }));
  if (links.every(({ choices }) => choices.length < 2)) return null;
  return (
    <details className="lab-links">
      <summary>{id ? "Input links" : "Active shader · " + graph.output}</summary>
      {links.map(({ key, choices }) => (
        <Field key={key} label={title(key)}>
          <SelectField label={(id || "Material") + " " + key + " link"}
            value={(node || graph)[key]} items={choices} disabled={choices.length < 2}
            onChange={(source) => update((g) => connect(g, ports, id, key, source))} />
        </Field>
      ))}
      <p>Reconnecting removes unused nodes. Undo restores the previous graph.</p>
    </details>
  );
}

export function FinishEditor({ draft, edit, spec }) {
  const d = draft.design, rep = draft.represent, isMap = draft.data.source === "map";
  const slots = [["subject", "Main structure"]];
  if (!isMap) slots.push(["ligand", "Ligand"]);
  if (rep.project) slots.push(["details", "Project details"]);
  d.layers.forEach((item, i) => slots.push(["layer." + i, title(item.id)]));
  const [chosen, setSlot] = useState("subject");
  const slot = slots.some(([value]) => value === chosen) ? chosen : "subject";
  const isLayer = slot.startsWith("layer.");
  const id = isLayer ? d.layers[Number(slot.slice(6))]?.material : d.bindings[slot];
  const g = d.materials.find((v) => v.id === id);
  const update = (action) => edit((r) => action(r.design.materials.find((v) => v.id === id)));
  const sources = d.materials.map((m) => [m.id, title(m.id)]);
  const active = activeMaterials(d);
  if (!isLayer) sources.unshift(["-", "Original finish"]);
  return (
    <>
      <div className="two-fields">
        <Field label="Apply to">
          <SelectField label="Material target" items={slots} value={slot} onChange={setSlot} />
        </Field>
        <Field label="Material graph">
          <SelectField label="Material graph" items={sources} value={id || "-"}
            onChange={(v) => edit((r) => bind(r.design, slot, v))} />
        </Field>
      </div>
      <div className="lab-flex">
        <Button variant="soft" disabled={d.materials.length >= 12} onClick={() =>
          edit((r) => bind(r.design, slot, addFinish(r.design, spec, isLayer ? "#cf8036" : null)))}>
          <Plus size={14} /> New material
        </Button>
        {g && <small>{g.nodes.length} / 18 nodes</small>}
        {d.materials.length > active.size &&
          <button className="text-button" onClick={() => edit((r) => {
            r.design.materials = r.design.materials.filter((graph) => active.has(graph.id));
          })}>Clear unused ({d.materials.length - active.size})</button>}
      </div>
      {slot === "subject" && (
        <div className="lab-card">
          <div className="lab-flex">
            <b>Source colors</b>
            {["ribbon", "cartoon"].includes(rep.style) && (
              <SelectField label="Color scheme" value={rep.color.scheme}
                items={["uniform", "chain", "secondary", "sequence"].map((k) => [k, title(k)])}
                onChange={(v) => edit((r) => { r.represent.color.scheme = v; })} />
            )}
          </div>
          {rep.color.scheme === "element" ? <p>The original surface uses element colors. Use a solid node to override them.</p> :
            <div className="lab-chips">
              {rep.color.palette.map((v, i) => (
                <input type="color" key={i} aria-label={"Source color " + (i + 1)} value={v}
                  onChange={(e) => edit((r) => { r.represent.color.palette[i] = e.target.value; })} />
              ))}
              {rep.color.palette.length < 8 && <button className="icon-only" aria-label="Add color"
                onClick={() => edit((r) => r.represent.color.palette.push("#e99b56"))}><Plus size={15} /></button>}
              {rep.color.palette.length > 1 && <button className="icon-only" aria-label="Remove last color"
                onClick={() => edit((r) => r.represent.color.palette.pop())}><Trash2 size={14} /></button>}
            </div>}
        </div>
      )}
      {g && <>
        <div className="lab-effects">
          {[["rim", "Edge tint"], ["grain", "Noise"], ["ramp", "Ramp"], ["glow", "Edge glow"]].map(([kind, label]) =>
            <button key={kind} disabled={g.nodes.length > (kind === "glow" ? 14 : 15)}
              onClick={() => update((graph) => extendGraph(graph, kind))}>+ {label}</button>)}
        </div>
        <div className="lab-graph">
          <LinkEditor graph={g} ports={spec.ports} update={update} />
          {g.nodes.map((node, i) => {
            const set = (k, v) => update((graph) => { graph.nodes[i][k] = v; });
            const params = Object.entries(node).filter(([k]) => k in numeric);
            const edges = ["a", "b", "factor", "color"].map((k) => node[k]).filter((v) => v && !v.startsWith("#"));
            return (
              <div key={node.id} className="lab-node">
                <div className="lab-flex"><b>{title(node.op)}</b>
                  {edges.length > 0 && <small>{edges.join(" + ")} <ChevronRight size={11} /></small>}
                  <code>{node.id}</code>
                </div>
                {["source", "color"].includes(node.op) && (
                  <button className="text-button" onClick={() => update((graph) => {
                    graph.nodes[i] = node.op === "source"
                      ? { id: node.id, op: "color", color: rep.color.palette[0] }
                      : { id: node.id, op: "source" };
                  })}>{node.op === "source" ? "Use a solid color" : "Use source colors"}</button>
                )}
                {["color", "low", "high"].filter((k) => node[k]?.startsWith("#")).map((key) =>
                  <Tint key={key} label={title(key)} value={node[key]} change={(v) => set(key, v)} />)}
                {params.map(([key, value]) =>
                  <Slider key={key} label={title(key)} min={numeric[key][0]} max={numeric[key][1]}
                    step={numeric[key][2]} value={value} change={(v) => set(key, v)} />)}
                <LinkEditor graph={g} node={node} ports={spec.ports} update={update} />
              </div>
            );
          })}
        </div>
      </>}
    </>
  );
}

export function LightEditor({ draft, edit }) {
  const stage = draft.stage, d = draft.design;
  const set = (key, value) => edit((r) => {
    if (typeof r.stage[key] === "object") r.stage[key].value = value;
    else r.stage[key] = value;
  });
  return (
    <>
      <div className="lab-card">
        <b>Backdrop</b>
        <Tint label="Top" value={stage.background_top || stage.background}
          change={(v) => set("background_top", v)} />
        <Tint label="Bottom" value={stage.background} change={(v) => set("background", v)} />
        {draft.render.transparent && <p>The background is transparent in the rendered PNG.</p>}
      </div>
      <div className="lab-card">
        <b>Studio lights</b>
        <Tint label="Key tint" value={d.key_tint || "#ffffff"}
          change={(v) => edit((r) => { r.design.key_tint = v; })} />
        <Slider label="Key rotation" min={-180} max={180} step={1} unit="°" value={d.key_angle || 0}
          change={(v) => edit((r) => { r.design.key_angle = v; })} />
        {["key_energy", "fill_energy", "rim_energy", "light_size"].map((key) => {
          const val = stage[key], size = key === "light_size";
          return <Slider key={key} label={title(key)} min={val.min ?? (size ? .1 : .01)}
            max={val.max ?? (size ? 5 : 100)} step={.01} value={resolved(val)} change={(v) => set(key, v)} />;
        })}
      </div>
      <Field label="View transform">
        <SelectField label="View transform" value={draft.render.view_transform} items={["AgX", "Standard"]}
          onChange={(v) => edit((r) => { r.render.view_transform = v; })} />
      </Field>
    </>
  );
}
