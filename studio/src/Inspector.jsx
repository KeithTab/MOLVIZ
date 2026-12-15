import { useEffect, useState } from "react";
import { Button } from "@radix-ui/themes";
import {
  SlidersHorizontal, FileBox, FolderOpen, Code2, Play, Aperture,
  Camera, Settings2, Sparkles, Layers, Loader2,
} from "lucide-react";
import { Field, SelectField } from "./controls";
import { resolved } from "./api";
import { designSummary } from "./graph";

const sizes = [[1280, 720], [1920, 1080], [3840, 2160], [1600, 1200],
  [1600, 1600], [1200, 1600], [1080, 1920]];
const label = (pair) => pair.join(" × ");

function OutputSize({ resolution, changeRender }) {
  const current = resolution.map(resolved);
  const options = sizes.filter((pair) => pair.every((v, i) =>
    v >= (resolution[i].min ?? 64) && v <= (resolution[i].max ?? 4096)));
  if (!options.some((s) => label(s) === label(current))) options.unshift(current);
  return (
    <SelectField
      label="Output resolution"
      value={label(current)}
      items={options.map(label)}
      onChange={(value) => {
        const pair = options.find((size) => label(size) === value);
        changeRender("resolution", resolution.map((item, i) =>
          typeof item === "object" ? { ...item, value: pair[i] } : pair[i]));
      }}
    />
  );
}

function Samples({ samples, changeRender }) {
  const count = resolved(samples), min = samples.min || 1, max = samples.max || 512;
  const [text, setText] = useState(String(count));
  useEffect(() => setText(String(count)), [count]);
  const apply = () => {
    const next = text ? Math.min(max, Math.max(min, Math.round(Number(text)))) : count;
    setText(String(next));
    if (next !== count) changeRender("samples", next);
  };
  return (
    <input type="number" min={min} max={max} value={text}
      onChange={(e) => setText(e.target.value)} onBlur={apply}
      onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }} />
  );
}

function Structure({ model, open }) {
  return (
    <div className="ins-section structure-summary">
      <div className="file-row">
        <div className="file-glyph"><FileBox size={20} /></div>
        <div>
          <b title={model?.path}>{model?.name || "No structure"}</b>
          <small>{model?.map ? "Density volume" : "Coordinate file"}</small>
        </div>
        <button className="icon-only" aria-label="Change structure" title="Change structure"
          onClick={() => open("import")}><FolderOpen size={17} /></button>
      </div>
      {model && !model.map && (
        <div className="stat-grid">
          <div>
            <b>{(model.residues || model.sugars || 0).toLocaleString()}</b>
            <small>{model.residues ? "Residues" : "DNA sugars"}</small>
          </div>
          <div>
            <b>{model.chains.length}</b>
            <small>Chains</small>
          </div>
          <div>
            <b>{model.atoms.toLocaleString()}</b>
            <small>Atoms</small>
          </div>
        </div>
      )}
      {model?.notes?.length > 0 && (
        <details className="selection-notes">
          <summary>Selection details</summary>
          {model.notes.map((note) => <p key={note}>{note}</p>)}
        </details>
      )}
    </div>
  );
}

export default function Inspector({
  model, recipe, cameraMode, setCameraMode, focalLength, presetName,
  changeRender, open, render, busy, loading,
}) {
  const disabled = busy || loading || !model;
  const { engine, contact_shadow, device, samples, resolution } = recipe.render;
  const palette = recipe.represent.color?.palette || [];
  return (
    <aside className="inspector" aria-label="Inspector">
      <div className="inspector-title">
        <SlidersHorizontal size={17} />
        <h3>Inspector</h3>
        <button className="icon-only" aria-label="Edit recipe JSON" title="Edit recipe JSON"
          onClick={() => open("editor")}><Code2 size={18} /></button>
      </div>
      <div className="ins-scroll">
        <Structure model={model} open={open} />
        <div className="ins-section active-recipe">
          <h4><Layers size={16} />{recipe.design ? "Composition" : "Active preset"}</h4>
          <div className="recipe-row">
            <b title={presetName}>{presetName}</b>
            <div className="color-chips" title="Recipe palette">
              {palette.slice(0, 5).map((color, i) =>
                <i key={i} style={{ backgroundColor: color }} title={color} />)}
            </div>
          </div>
          {recipe.design && <small>{designSummary(recipe.design)}</small>}
          <Button className="lab-action" variant="soft" disabled={!model || loading}
            onClick={() => open("style")}>
            <Sparkles size={16} />Style lab
          </Button>
        </div>
        <div className="ins-section camera-section">
          <h4><Camera size={16} />Camera<span>{focalLength} mm</span></h4>
          <SelectField label="Composition" value={model?.map ? "recipe" : cameraMode}
            disabled={model?.map} onChange={setCameraMode}
            items={[["view", "Interactive 3D view"], ["recipe", "Preset camera"]]} />
        </div>
        <div className="ins-section render-settings">
          <h4><Settings2 size={16} />Render settings</h4>
          <div className="two-fields">
            <Field label="Engine">
              <SelectField label="Render engine" value={engine} disabled={!!contact_shadow}
                onChange={(v) => changeRender("engine", v)}
                items={[["cycles", "Cycles"], ["eevee", "EEVEE"]]} />
            </Field>
            <Field label="Device">
              <SelectField label="Compute device" value={device || "auto"} disabled={engine !== "cycles"}
                onChange={(v) => changeRender("device", v)} items={[
                  ["auto", "Automatic"], ["cuda", "CUDA"], ["optix", "OptiX"], ["cpu", "CPU"]]} />
            </Field>
          </div>
          <div className="two-fields output-fields">
            <Field label="Samples"><Samples {...{ samples, changeRender }} /></Field>
            <Field label="Output"><OutputSize {...{ resolution, changeRender }} /></Field>
          </div>
        </div>
      </div>
      <div className="ins-actions">
        <Button variant="outline" disabled={disabled} onClick={() => render(true)}>
          <Play size={15} />Render preview
        </Button>
        <Button className="render-action" disabled={disabled} onClick={() => render(false)}>
          {busy ? <Loader2 className="spin" size={18} /> : <Aperture size={18} />}Render figure
        </Button>
      </div>
    </aside>
  );
}
