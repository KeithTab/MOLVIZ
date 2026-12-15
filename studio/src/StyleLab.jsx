import { useEffect, useRef, useState } from "react";
import { Button, SegmentedControl } from "@radix-ui/themes";
import { Check, Download, Layers3, Loader2, RotateCcw, Sparkles, Undo2 } from "lucide-react";
import { call, saveJson } from "./api";
import { designSummary } from "./graph";
import { Field, Modal } from "./controls";
import ReferenceField, { Slider, Swatches } from "./ReferenceField";
import { FinishEditor, LightEditor } from "./FinishEditor";
import LayerEditor from "./LayerEditor";
import Viewport from "./Viewport";

const tabs = ["Create", "Materials", "Layers", "Lighting"];

export function CompareStyle({ comparison, figure, reference, onClose }) {
  const panels = [["Reference", reference?.image, comparison.reference],
    ["Blender render", figure, comparison.observed]];
  return (
    <Modal title="Compare style" open onClose={onClose} className="style-lab">
      <div className="lab-comparison">
        {panels.map(([label, image, metrics]) => (
          <div key={label}>
            <b>{label}</b>
            {image ? <img src={image} alt={label} /> :
              <div className="lab-palette-only">The recipe stores measurements only.</div>}
            <Swatches colors={metrics.palette} />
            <div className="lab-caption">
              <small>Contrast · {Math.round(metrics.contrast * 100)}%</small>
              <small>Highlight · {Math.round(metrics.highlight * 100)}%</small>
              <small>Coverage · {Math.round(metrics.coverage * 100)}%</small>
            </div>
          </div>
        ))}
      </div>
      <p className="lab-hint">Appearance distance · {comparison.distance.toFixed(4)}. Lower values mean closer colors, background, contrast and highlights. Geometry is checked separately.</p>
    </Modal>
  );
}

export default function StyleLab({ recipe, model, spec, settings, camera, onApply, onClose }) {
  const [draft, setDraft] = useState(null), [history, setHistory] = useState([]),
    [tab, setTab] = useState("Create"), [error, setError] = useState(""),
    [guide, setGuide] = useState(model), [guideError, setGuideError] = useState(""),
    [loading, setLoading] = useState(false), [updating, setUpdating] = useState(false),
    [mode, setMode] = useState("orbit"), [brief, setBrief] = useState(""),
    [reference, setReference] = useState(null), [fresh, setFresh] = useState(false),
    [strength, setStrength] = useState(1), [useModel, setUseModel] = useState(false),
    [share, setShare] = useState(false), [message, setMessage] = useState("");
  const pose = useRef(camera), dirty = useRef(!!camera), changed = useRef(false),
    initial = useRef(null), lastGeneration = useRef(""), generationBase = useRef(null);
  const params = JSON.stringify([brief, reference?.profile.sha256, strength, fresh, useModel, share]);
  const pending = params !== lastGeneration.current && !!(reference || brief.trim() || fresh);
  const planner = settings.models.planner;
  useEffect(() => {
    const input = structuredClone(recipe);
    input.data.source = model.kind;
    input.data.id = model.map ? model.name : model.name.replace(/\.[^.]+$/, "");
    call("recipe", { recipe: input, migrate: true }).then((r) => {
      initial.current = r;
      setDraft(r);
    }).catch((e) => setError(String(e)));
  }, []);
  useEffect(() => {
    if (!draft) return;
    let alive = true;
    setUpdating(true);
    const timer = setTimeout(async () => {
      try {
        const result = await call("structure", { value: model.path, kind: model.kind, recipe: draft });
        if (!alive) return;
        setGuide(result);
        setGuideError("");
      } catch (e) {
        if (alive) setGuideError(String(e));
      } finally {
        if (alive) setUpdating(false);
      }
    }, 320);
    return () => { alive = false; clearTimeout(timer); };
  }, [draft]);

  function install(next) {
    setHistory((prev) => [...prev.slice(-23), draft]);
    setDraft(next);
    setError("");
    setMessage("");
  }
  function edit(operation) {
    generationBase.current = null;
    const next = structuredClone(draft);
    operation(next);
    next.id = "composition_v2";
    next.provenance.verified = null;
    next.provenance.confidence = "low";
    install(next);
  }
  async function task(fn) {
    setLoading(true);
    setError("");
    setMessage("");
    try { await fn(); } catch (e) { setError(String(e)); }
    finally { setLoading(false); }
  }
  const generate = () => task(async () => {
    generationBase.current ??= draft;
    const next = await call("compose", {
      recipe: generationBase.current, version: model.version, brief, fresh, strength,
      reference: reference?.path, fingerprint: reference?.profile.sha256,
      use_model: useModel, send_reference: useModel && share && !!reference,
    });
    install(next);
    lastGeneration.current = params;
    setMessage("Draft ready · inspect the layers and materials or apply to your scene.");
  });
  const finish = (save) => task(async () => {
    const result = structuredClone(draft);
    if (dirty.current && pose.current && !model.map) {
      delete result.camera.roll;
      Object.assign(result.camera, structuredClone(pose.current));
      result.constraints.no_clipping = false;
    }
    const path = save ? await saveJson() : undefined;
    if (save && !path) return;
    const valid = await call("recipe", { recipe: result, save, path });
    if (save) setMessage("Recipe exported");
    else onApply(valid, changed.current ? pose.current : null, reference);
  });
  const summary = draft?.design;
  const profile = reference?.profile || summary?.reference;
  const colorStrip = profile?.palette || draft?.represent.color.palette;
  return (
    <Modal title="Style lab" open onClose={onClose} className="style-lab">
      {!draft ? <p role="status">{error || "Loading scene…"}</p> :
        <>
          <div className="lab-body">
            <div className="lab-visual">
              <div className="lab-caption">
                <span><i /> {model.name}</span>
                {updating ? <Loader2 size={14} className="spin" /> : <small>3D GUIDE</small>}
              </div>
              <div className="stage-wrap" style={{ "--aspect": guide.resolution ? guide.resolution[0] / guide.resolution[1] : 16 / 9 }}>
                {guide.mesh && guide.camera ?
                  <Viewport model={guide} cameraSpec={guide.camera}
                    aspect={guide.resolution[0] / guide.resolution[1]} poseRef={pose}
                    dirtyRef={dirty} mode={mode} setMode={setMode}
                    onEdit={() => { dirty.current = changed.current = true; }}
                    onFocus={(name) => setMessage(name)} /> :
                  <div className="lab-volume"><Layers3 size={32} />Render a preview to inspect the density contour.</div>}
              </div>
              <div className="lab-summary">
                <div className="lab-caption"><b>{profile ? "Reference palette" : "Source palette"}</b>
                  <small>{designSummary(summary)}</small>
                </div>
                <Swatches colors={colorStrip} />
                <div className="lab-hex">{colorStrip.slice(0, 5).map((v, i) => <code key={i}>{v}</code>)}</div>
                <p>Orbit to adjust the figure camera. Use Render preview for the final shaders, annotations and shadows.</p>
                {guide.notes?.length > 0 && <details><summary>Selection notes</summary>
                  {guide.notes.map((note, i) => <p key={i}>{note}</p>)}</details>}
              </div>
            </div>
            <div className="lab-side">
              <div className="lab-tabs">
                {tabs.map((name) => (
                  <button key={name} aria-pressed={tab === name} onClick={() => setTab(name)}>{name}</button>
                ))}
              </div>
              <fieldset className="lab-pane" key={tab} disabled={loading}>
                {tab === "Create" && (
                  <>
                    <SegmentedControl.Root size="2" value={fresh ? "new" : "current"}
                      onValueChange={(v) => setFresh(v === "new")}>
                      <SegmentedControl.Item value="current">Current scene</SegmentedControl.Item>
                      <SegmentedControl.Item value="new">New composition</SegmentedControl.Item>
                    </SegmentedControl.Root>
                    <p className="lab-hint">{fresh
                      ? "Start from the current coordinates without retrieving a preset."
                      : "Restyle the current recipe. Keep your coordinates and camera."}</p>
                    <Field label="Creative brief · optional">
                      <textarea rows={3} aria-label="Creative brief"
                        placeholder="Teal ribbon, matte finish, soft envelope and ligand distances…"
                        value={brief} onChange={(e) => setBrief(e.target.value)} />
                    </Field>
                    <ReferenceField reference={reference} onLoading={setLoading}
                      onChange={(ref) => { setReference(ref); setShare(false); }} />
                    {reference && <Slider label="Strength" min={1} max={100} step={1} unit="%"
                      value={strength * 100} change={(v) => setStrength(v / 100)} />}
                    {planner ? <>
                      <label className="lab-option"><input type="checkbox" checked={useModel}
                        onChange={(e) => { setUseModel(e.target.checked); setShare(false); }} />
                        Use planner · {planner.model || "Newest dated model"}</label>
                      {useModel && reference && <label className="lab-option">
                        <input type="checkbox" checked={share} onChange={(e) => setShare(e.target.checked)} />
                        Send a reference thumbnail to this planner</label>}
                    </> : null}
                    <p className="lab-hint">{useModel
                      ? "The planner receives the brief, appearance measurements and selection summary."
                      : "Local analysis · images stay on this device."}</p>
                    <Button onClick={generate} disabled={!fresh && !brief.trim() && !reference}>
                      {loading ? <Loader2 size={15} className="spin" /> : <Sparkles size={15} />} Generate draft
                    </Button>
                  </>
                )}
                {tab === "Materials" && <FinishEditor {...{draft, edit, spec}} />}
                {tab === "Layers" && <LayerEditor {...{draft, edit, spec, model}} />}
                {tab === "Lighting" && <LightEditor {...{draft, edit}} />}
              </fieldset>
            </div>
          </div>
          <div className="lab-feedback" role={error || guideError ? "alert" : "status"}>
            {error || guideError ? <span className="lab-error">{error || guideError}</span> :
              pending ? "Generate the draft to apply your latest brief or reference." : message}
          </div>
          <div className="modal-actions">
            <button className="text-button" disabled={loading || !history.length} onClick={() => {
              generationBase.current = null;
              setDraft(history.at(-1)); setHistory(history.slice(0, -1)); setError(""); setMessage("Edit undone");
            }}><Undo2 size={14} /> Undo</button>
            <button className="text-button" disabled={loading} onClick={() => {
              install(initial.current); setReference(null); setShare(false); setFresh(false);
              setBrief(""); lastGeneration.current = "";
              generationBase.current = null;
              pose.current = camera; dirty.current = !!camera; changed.current = false;
            }}><RotateCcw size={14} /> Reset</button>
            <div className="lab-spacer" />
            <Button variant="soft" onClick={() => finish(true)} disabled={loading || pending || !!guideError}>
              <Download size={14} /> Save JSON</Button>
            <Button onClick={() => finish(false)} disabled={loading || updating || pending || !!guideError}>
              <Check size={14} /> Apply to scene
            </Button>
          </div>
        </>}
    </Modal>
  );
}
