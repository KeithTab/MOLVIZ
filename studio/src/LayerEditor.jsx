import { useState } from "react";
import { Button } from "@radix-ui/themes";
import { ChevronDown, ChevronUp, Layers3, Plus, Trash2 } from "lucide-react";
import { Field, SelectField } from "./controls";
import { Slider } from "./ReferenceField";
import { resolved, pretty } from "./api";

const layerTypes = [
  ["envelope", "Gaussian envelope"], ["atoms", "Atom spheres"],
  ["trace", "Backbone tube"], ["ribbon", "Ribbon segment"], ["distances", "Distance guides"],
  ["profile", "Custom profile sweep"],
];
const scopes = [
  ["protein", "Protein atoms"], ["backbone", "Cα anchors"],
  ["site", "Site residues"], ["ligand", "Ligand atoms"],
];
const labels = {
  spacing: "Grid spacing", sigma: "Gaussian σ", level: "Iso level", scale: "Radius scale",
  radius: "Radius", width: "Width", thickness: "Thickness", cutoff: "Cutoff", limit: "Guide limit",
  twist: "Twist", start_scale: "Start scale", end_scale: "End scale",
};

function SectionEditor({ section, update }) {
  const [point, setPoint] = useState(0);
  const selected = Math.min(point, section.length - 1);
  function regular(count) {
    update((l) => {
      l.section = Array.from({ length: count }, (_, i) => {
        const a = i * Math.PI * 2 / count;
        return [Math.cos(a), Math.sin(a)].map((v) => Number(v.toFixed(4)));
      });
    });
    setPoint(0);
  }
  return (
    <>
      <p>Choose a vertex to edit the convex cross-section around each Cα anchor.</p>
      <div className="lab-profile">
        <svg viewBox="-1.25 -1.25 2.5 2.5" aria-label="Cross-section">
          <path d="M-1 0 H1 M0 -1 V1" stroke="#bfc5dc" strokeWidth=".02" />
          <polygon points={section.map(([x,y]) => x + "," + -y).join(" ")}
            fill="#6761ed36" stroke="#584bdc" strokeWidth=".035" />
          {section.map(([x,y], i) =>
            <circle key={i} cx={x} cy={-y} r=".075" fill={selected === i ? "#db7220" : "#4339bb"}
              onClick={() => setPoint(i)} />)}
        </svg>
        <div>
          <div className="lab-effects">
            {[3, 4, 6, 8, 12].map((n) => <button key={n} onClick={() => regular(n)}>{n}</button>)}
          </div>
          <SelectField label="Profile vertex" value={String(selected)}
            items={section.map((_, i) => [String(i), "Vertex " + (i + 1)])}
            onChange={(v) => setPoint(Number(v))} />
          {["X", "Y"].map((axis, i) =>
            <Slider key={axis} label={axis} min={-1} max={1} value={section[selected][i]}
              change={(v) => update((l) => { l.section[selected][i] = v; })} />)}
        </div>
      </div>
    </>
  );
}

export function unique(prefix, items) {
  let i = 1;
  while (items.some((n) => n.id === prefix + "_" + i)) i++;
  return prefix + "_" + i;
}

export function addFinish(design, spec, color = null, opacity = 1) {
  const graph = structuredClone(spec.material);
  graph.id = unique("finish", design.materials);
  if (color) Object.assign(graph.nodes[0], { op: "color", color });
  graph.nodes.at(-1).opacity = opacity;
  design.materials.push(graph);
  return graph.id;
}

function allow(r, role) {
  if (!r.constraints.allowed_objects.includes(role)) r.constraints.allowed_objects.push(role);
}

function enableLigand(r) {
  if (!r.represent.ligand && !r.represent.site_anchor) {
    r.represent.ligand = "*";
    allow(r, "ball_stick");
  }
}

export default function LayerEditor({ draft, edit, spec, model }) {
  const [type, pick] = useState("envelope"), [selected, select] = useState(0);
  const design = draft.design, rep = draft.represent;
  const index = Math.min(selected, design.layers.length - 1);
  const layer = design.layers[index], sel = layer?.selection;
  const update = (fn) => edit((r) => fn(r.design.layers[index], r));
  function add() {
    edit((r) => {
      const d = r.design, shell = type === "envelope";
      const material = d.materials.length >= 12 ? d.materials.at(-1).id :
        addFinish(d, spec, shell ? "#8bb6c2" : "#d88b35", shell ? .18 : 1);
      d.layers.push({ id: unique(type, d.layers), kind: type,
        selection: type === "atoms" ? { scope: "site", radius: 4.5 } : { scope: "protein" },
        material, ...spec.layers[type] });
      allow(r, "molecular_layer");
      if (type === "distances" || type === "atoms") enableLigand(r);
    });
    select(design.layers.length);
  }
  function reorder(delta) {
    edit((r) => {
      const rows = r.design.layers;
      const [moving] = rows.splice(index, 1);
      rows.splice(index + delta, 0, moving);
    });
    select(index + delta);
  }
  if (model.map) return (
    <div className="lab-card">
      <h4>Density isosurface</h4>
      <p>Coordinate layers require a PDB or mmCIF structure. Edit this volume’s contour here.</p>
      <Field label="Isovalue">
        <input type="number" step="any" value={resolved(draft.data.isovalue)}
          onChange={(e) => edit((r) => { r.data.isovalue = Number(e.target.value); })} />
      </Field>
      <Slider label="Grid stride" value={resolved(draft.data.stride)} min={1} max={64} step={1}
        change={(v) => edit((r) => { r.data.stride = v; })} />
    </div>
  );
  return (
    <>
      <div className="lab-base">
        <Layers3 size={16} />
        <b>Base</b>
        {["cartoon", "ribbon"].includes(rep.style) && !model.dnaOnly ?
          <SelectField label="Backbone representation" value={rep.style}
            items={[["cartoon", "Cartoon"], ["ribbon", "Ribbon"]]}
            onChange={(style) => edit((r) => { r.represent.style = style; allow(r, style); })} /> :
          <span>{model.dnaOnly ? "DNA rails" : pretty(rep.style)}</span>}
        {!rep.ligand && !rep.site_anchor && !model.dnaOnly && (
          <button className="text-button" onClick={() => edit(enableLigand)}>+ Ligand</button>
        )}
        {rep.ligand && <span>Ligand · {rep.ligand === "*" ? "Auto" : rep.ligand}</span>}
      </div>
      <div className="lab-flex">
        <SelectField label="New layer type" value={type} items={layerTypes} onChange={pick} />
        <Button variant="soft" disabled={design.layers.length >= 6} onClick={add}>
          <Plus size={14} /> Add layer
        </Button>
      </div>
      {!layer && <p className="lab-hint">Add up to six coordinate layers. The base structure and its annotations stay visible.</p>}
      <div className="lab-layer-list">
        {design.layers.map((item, i) => (
          <button key={item.id} aria-pressed={index === i} onClick={() => select(i)}>
            {i + 1} · {pretty(item.id)}
          </button>
        ))}
      </div>
      {layer && (
        <div className="lab-card" key={layer.id}>
          <div className="lab-flex">
            <b>{layerTypes.find(([k]) => k === layer.kind)[1]}</b>
            <button aria-label="Move layer up" className="icon-only" disabled={index === 0} onClick={() => reorder(-1)}><ChevronUp size={15} /></button>
            <button aria-label="Move layer down" className="icon-only" disabled={index === design.layers.length - 1} onClick={() => reorder(1)}><ChevronDown size={15} /></button>
            <button aria-label="Remove layer" className="icon-only" onClick={() => edit((r) => r.design.layers.splice(index, 1))}><Trash2 size={14} /></button>
          </div>
          {layer.kind === "envelope" && <p>Illustrative surface from atom coordinates. Grid spacing and σ use Å.</p>}
          {layer.kind === "distances" && <p>Nearest heavy-atom distances to a ligand. Dashed guides do not indicate bonds.</p>}
          <div className="two-fields">
            <Field label="Selection">
              <SelectField label="Layer selection" value={sel.scope}
                items={scopes.filter(([k]) => k !== "ligand" || ["atoms", "envelope"].includes(layer.kind))}
                onChange={(scope) => update((item, r) => {
                  item.selection.scope = scope;
                  if (scope === "site") item.selection.radius = 4.5;
                  else delete item.selection.radius;
                  if (["site", "ligand"].includes(scope)) enableLigand(r);
                })} />
            </Field>
            <Field label="Material">
              <SelectField label="Layer material" value={layer.material} items={design.materials.map((g) => g.id)}
                onChange={(id) => update((item) => { item.material = id; })} />
            </Field>
          </div>
          <div className="lab-selection">
            <Field label="Chain">
              <input maxLength={16} placeholder="All" value={sel.chain || ""} aria-label="Layer chain"
                onChange={(e) => update((item) => {
                  if (e.target.value) item.selection.chain = e.target.value;
                  else delete item.selection.chain;
                })} />
            </Field>
            {["start", "end"].map((field, i) => (
              <Field key={field} label={i ? "Through residue" : "From residue"}>
                <input type="number" step={1} placeholder={i ? "Last" : "First"}
                  aria-label={"Residue " + field} value={sel[field] ?? ""}
                  onChange={(e) => update((item) => {
                    if (e.target.value === "") delete item.selection[field];
                    else item.selection[field] = Number(e.target.value);
                  })} />
              </Field>
            ))}
          </div>
          {sel.scope === "site" && <Slider label="Site radius" value={sel.radius}
            min={1} max={25} step={.1} unit=" Å" change={(v) => update((item) => { item.selection.radius = v; })} />}
          {layer.kind === "profile" && <SectionEditor section={layer.section} update={update} />}
          {Object.entries(spec.bounds[layer.kind]).map(([field, rule]) =>
            <Slider key={field} label={labels[field]} value={layer[field]} min={rule.minimum}
              max={rule.maximum} step={rule.type === "integer" || field === "twist" ? 1 : .01}
              unit={field === "twist" ? "°" : /scale|level|limit/.test(field) ? "" : " Å"}
              change={(v) => update((item) => { item[field] = v; })} />)}
        </div>
      )}
    </>
  );
}
