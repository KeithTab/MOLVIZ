import { Button } from "@radix-ui/themes";
import {
  SlidersHorizontal,
  FileBox,
  FolderOpen,
  Code2,
  Play,
} from "lucide-react";
import { Field, SelectField } from "./controls";
import { resolved } from "./api";
export default function Inspector({
  model,
  recipe,
  cameraMode,
  setCameraMode,
  focalLength,
  presetName,
  changeRender,
  open,
  preview,
  disabled,
}) {
  return (
    <aside className="inspector">
      <div className="inspector-title">
        <SlidersHorizontal size={18} />
        <h3>Inspector</h3>
      </div>
      <div className="ins-section">
        <h4>Structure</h4>
        <div className="file-row">
          <div className="file-glyph">
            <FileBox size={18} />
          </div>
          <div>
            <b title={model?.path}>{model?.name || "No structure"}</b>
            <small>{model?.map ? "Density volume" : "Coordinate file"}</small>
          </div>
          <button aria-label="Change structure" onClick={() => open("import")}>
            <FolderOpen size={15} />
          </button>
        </div>
        {model && !model.map && (
          <div className="stat-grid">
            <div>
              <b>{model.residues || model.sugars}</b>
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
            {model.notes.map((note) => (
              <p key={note}>{note}</p>
            ))}
          </details>
        )}
      </div>
      <div className="ins-section">
        <h4>Camera</h4>
        <Field label="Composition">
          <SelectField
            label="Composition"
            value={model?.map ? "recipe" : cameraMode}
            disabled={model?.map}
            onChange={setCameraMode}
            items={[
              ["view", "Interactive 3D view"],
              ["recipe", "Preset camera"],
            ]}
          />
        </Field>
        <div className="inline-data">
          <span>Focal length</span>
          <b>{focalLength} mm</b>
        </div>
      </div>
      <div className="ins-section">
        <h4>Render settings</h4>
        <Field label="Engine">
          <SelectField
            label="Render engine"
            value={recipe.render.engine}
            disabled={!!recipe.render.contact_shadow}
            onChange={(v) => changeRender("engine", v)}
            items={[
              ["cycles", "Cycles"],
              ["eevee", "EEVEE"],
            ]}
          />
        </Field>
        <Field label="Compute device">
          <SelectField
            label="Compute device"
            value={recipe.render.device || "auto"}
            disabled={recipe.render.engine !== "cycles"}
            onChange={(v) => changeRender("device", v)}
            items={[
              ["auto", "Automatic"],
              ["cuda", "CUDA"],
              ["optix", "OptiX"],
              ["cpu", "CPU"],
            ]}
          />
        </Field>
        <div className="two-fields">
          <Field label="Samples">
            <input
              type="number"
              min={recipe.render.samples?.min || 1}
              max={recipe.render.samples?.max || 512}
              value={resolved(recipe.render.samples)}
              onChange={(e) =>
                changeRender("samples", Math.max(1, Number(e.target.value)))
              }
            />
          </Field>
          <Field label="Output">
            <div className="readonly">
              {recipe.render.resolution.join(" × ")}
            </div>
          </Field>
        </div>
      </div>
      <div className="ins-section active-recipe">
        <small>ACTIVE PRESET</small>
        <b>{presetName}</b>
        <button className="text-button" onClick={() => open("editor")}>
          <Code2 size={14} />
          Edit recipe JSON
        </button>
      </div>
      <div className="ins-actions">
        <Button variant="soft" disabled={disabled} onClick={preview}>
          <Play size={14} />
          Render preview
        </Button>
      </div>
    </aside>
  );
}
