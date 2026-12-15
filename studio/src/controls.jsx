import { useId, useRef, useState } from "react";
import { Dialog, Select, Button } from "@radix-ui/themes";
import {
  X,
  FolderOpen,
  FileJson,
  Check,
  Search,
  Layers3,
  Boxes,
  Dna,
  ScanLine,
  Box,
  Waypoints,
  Sun,
  PanelTop,
  Focus,
  Hexagon,
  AlignVerticalSpaceAround,
} from "lucide-react";
import { call, choose, saveJson, structureFiles } from "./api";
import { ModelServiceFields, providerLabels } from "./ModelServiceFields";
export function Modal({ title, open, onClose, children, wide = false, className = "" }) {
  const heading = useRef(null);
  return (
    <Dialog.Root open={open} onOpenChange={(v) => !v && onClose()}>
      <Dialog.Content
        aria-describedby={undefined}
        onOpenAutoFocus={(event) => {
          event.preventDefault();
          const target = heading.current?.closest('[role="dialog"]')?.querySelector("[data-autofocus]");
          (target || heading.current)?.focus({ preventScroll: true });
        }}
        className={`modal ${wide ? "wide" : ""} ${className}`}
      >
        <div className="modal-head">
          <Dialog.Title ref={heading} tabIndex={-1}>{title}</Dialog.Title>
          <Dialog.Close>
            <button className="icon-only" aria-label="Close dialog">
              <X size={19} />
            </button>
          </Dialog.Close>
        </div>
        {children}
      </Dialog.Content>
    </Dialog.Root>
  );
}
export function SelectField({
  value,
  onChange,
  items,
  label,
  disabled = false,
}) {
  return (
    <Select.Root value={value} onValueChange={onChange} disabled={disabled}>
      <Select.Trigger className="select" aria-label={label} />
      <Select.Content position="popper">
        {items.map((x) => {
          const [v, t] = Array.isArray(x) ? x : [x, x];
          return (
            <Select.Item key={v} value={v}>
              {t}
            </Select.Item>
          );
        })}
      </Select.Content>
    </Select.Root>
  );
}
export function Field({ label, children }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}
export function SearchField({ label, placeholder, value, onChange, autoFocus = false }) {
  return (
    <div className="search-field">
      <Search size={16} />
      <input aria-label={label} placeholder={placeholder} data-autofocus={autoFocus ? "" : undefined}
        value={value} onChange={(e) => onChange(e.target.value)} />
      {value && <button aria-label="Clear search" onClick={() => onChange("")}><X size={15} /></button>}
    </div>
  );
}
export function PathField({
  value,
  onChange,
  label,
  extensions,
  directory = false,
  autoFocus = false,
  current,
}) {
  const id = useId();
  return (
    <div className="field">
      <div className="path-label">
        <label htmlFor={id}>{label}</label>
        {current && current.path !== value && (
          <button className="text-button" type="button" title={current.path}
            onClick={() => onChange(current.path)}>
            Use {current.name}
          </button>
        )}
      </div>
      <div className="input-pair">
        <input
          id={id}
          value={value || ""}
          data-autofocus={autoFocus ? "" : undefined}
          onChange={(e) => onChange(e.target.value)}
          aria-label={label}
        />
        <button
          title={"Choose " + label}
          type="button"
          onClick={async () => {
            const p = await choose(label, extensions, directory);
            if (p) onChange(p);
          }}
        >
          <FolderOpen size={16} />
        </button>
      </div>
    </div>
  );
}
export function Editor({ recipe, onApply, onClose, fail }) {
  const [raw, setRaw] = useState(JSON.stringify(recipe, null, 2));
  async function act(action) {
    try {
      if (action === "load") {
        const path = await choose("Open recipe", ["json"]);
        if (path)
          setRaw(JSON.stringify(await call("recipe", { path }), null, 2));
        return;
      }
      const parsed = JSON.parse(raw);
      if (action === "save") {
        const path = await saveJson();
        if (path) await call("recipe", { recipe: parsed, save: true, path });
        return;
      }
      const result = await call("recipe", { recipe: parsed });
      onApply(result);
      onClose();
    } catch (e) {
      fail(e);
    }
  }
  return (
    <Modal title="Recipe editor" open onClose={onClose} wide>
      <textarea
        className="code-input"
        data-autofocus=""
        aria-label="Recipe JSON"
        value={raw}
        spellCheck={false}
        onChange={(e) => setRaw(e.target.value)}
      />
      <div className="modal-actions">
        <Button variant="soft" onClick={() => act("load")}>
          Open JSON
        </Button>
        <Button variant="soft" onClick={() => act("save")}>
          Export JSON
        </Button>
        <Button onClick={() => act("apply")}>Apply recipe</Button>
      </div>
    </Modal>
  );
}
export function Settings({
  settings,
  blender,
  endpoints,
  onSave,
  onClose,
  fail,
}) {
  const [draft, set] = useState(structuredClone(settings));
  const change = (k, v) => set({ ...draft, [k]: v });
  const model = (role, values) =>
    change("models", { ...draft.models, [role]: values });
  return (
    <Modal title="Workspace settings" open onClose={onClose} wide>
      <PathField
        label="Workspace directory"
        directory
        value={draft.workspace}
        onChange={(v) => change("workspace", v)}
      />
      <PathField
        label="Blender executable"
        value={draft.blender}
        onChange={(v) => change("blender", v)}
      />
      <small className="muted wrap">Default · {blender}</small>
      <div className="row-title">
        <h3>Model services</h3>
        <button
          className="text-button"
          onClick={async () => {
            try {
              const path = await choose("Open model configuration", ["json"]);
              if (path) change("models", await call("model_config", { path }));
            } catch (e) {
              fail(e);
            }
          }}
        >
          <FileJson size={14} />
          Import configuration
        </button>
      </div>
      {["planner", "critic"].map((role) => {
        const s = draft.models[role],
          provider = s ? (s.provider ?? "compatible") : "local",
          name = role === "planner" ? "Planner" : "Image critic";
        return (
          <div className="model-setting" key={role}>
            <Field label={name}>
              <SelectField
                label={name}
                value={provider}
                onChange={(v) =>
                  model(role, v === "local" ? null : { provider: v, model: "" })
                }
                items={[
                  [
                    "local",
                    role === "planner" ? "Local rules" : "Manual review",
                  ],
                  ...Object.entries(providerLabels),
                ]}
              />
            </Field>
            {s && (
              <ModelServiceFields
                role={role}
                name={name}
                spec={s}
                provider={provider}
                endpoints={endpoints}
                onChange={(values) => model(role, values)}
              />
            )}
          </div>
        );
      })}
      <div className="modal-actions">
        <Button
          onClick={async () => {
            try {
              onSave(await call("preferences", draft));
              onClose();
            } catch (e) {
              fail(e);
            }
          }}
        >
          Save settings
        </Button>
      </div>
    </Modal>
  );
}
export function ImportDialog({ initial, onApply, onClose }) {
  const [input, set] = useState(initial || ""),
    [kind, source] = useState("auto");
  return (
    <Modal title="Import structure" open onClose={onClose}>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (input.trim()) {
            onApply(input.trim(), kind);
            onClose();
          }
        }}
      >
        <PathField
          label="PDB accession or local file"
          autoFocus
          value={input}
          onChange={set}
          extensions={structureFiles}
        />
        <Field label="Source format">
          <SelectField
            label="Source format"
            value={kind}
            onChange={source}
            items={[
              ["auto", "Detect automatically"],
              ["pdb", "PDB"],
              ["mmcif", "mmCIF"],
              ["map", "Density map"],
            ]}
          />
        </Field>
        <div className="modal-actions">
          <Button type="submit" disabled={!input.trim()}>
            Load structure
          </Button>
        </div>
      </form>
    </Modal>
  );
}
const projectIcons = {
  design_cover_v1: PanelTop,
  design_site_macro_v1: Focus,
  chemistry_plate_v1: Hexagon,
  chemistry_shadow_v1: Sun,
  biochemistry_section_v1: ScanLine,
  biochemistry_inner_fold_v1: Boxes,
  bj_neighborhood_v1: Waypoints,
  bj_ensemble_v1: Layers3,
  bj_bilayer_v1: AlignVerticalSpaceAround,
  bj_dna_v1: Dna,
};
export function PresetCard({ item, active, select, thumb }) {
  const Icon = projectIcons[item.id] || Box;
  return (
    <button
      className={"preset " + (active ? "selected" : "")}
      onClick={() => select(item)}
      aria-label={item.name}
      aria-pressed={active}
      title={item.name + " · " + item.group}
    >
      <div className={"preset-art p-" + item.id}>
        {thumb ? (
          <img src={thumb} alt="" draggable={false} />
        ) : (
          <Icon size={34} strokeWidth={1.25} />
        )}
        {active && (
          <span className="check">
            <Check size={11} strokeWidth={3} />
          </span>
        )}
      </div>
      <span className="preset-title">{item.name}</span>
    </button>
  );
}
export function ImageViewer({ image, onClose }) {
  const [zoom, setZoom] = useState(null),
    pan = useRef(null),
    area = useRef(null);
  const size = (v) => setZoom(Math.min(4, Math.max(0.1, v)));
  return (
    <Modal title="Rendered figure" open wide onClose={onClose}>
      <div className="image-controls">
        <Button size="1" variant="soft" onClick={() => setZoom(null)}>
          Fit
        </Button>
        <Button size="1" variant="soft" onClick={() => size(1)}>
          1:1
        </Button>
        <Button
          size="1"
          variant="soft"
          onClick={() => size((zoom || 0.5) * 1.25)}
        >
          Zoom in
        </Button>
        <Button
          size="1"
          variant="soft"
          onClick={() => size((zoom || 0.5) / 1.25)}
        >
          Zoom out
        </Button>
      </div>
      <div
        className="zoom-image"
        ref={area}
        onPointerDown={(e) => {
          if (e.pointerType === "mouse") {
            area.current.setPointerCapture(e.pointerId);
            pan.current = [
              e.clientX,
              e.clientY,
              area.current.scrollLeft,
              area.current.scrollTop,
            ];
          }
        }}
        onPointerUp={() => (pan.current = null)}
        onPointerMove={(e) => {
          if (pan.current) {
            const [x, y, l, t] = pan.current;
            area.current.scrollTo(l + x - e.clientX, t + y - e.clientY);
          }
        }}
      >
        <img
          draggable={false}
          src={image}
          alt="Full-resolution molecular figure"
          ref={(el) => {
            if (el && el.complete)
              el.style.width = zoom ? el.naturalWidth * zoom + "px" : "100%";
          }}
          onLoad={(e) =>
            (e.target.style.width = zoom
              ? e.target.naturalWidth * zoom + "px"
              : "100%")
          }
        />
      </div>
    </Modal>
  );
}
