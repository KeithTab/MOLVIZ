import { useEffect, useState } from "react";
import { SegmentedControl } from "@radix-ui/themes";
import {
  Box, FileBox, FolderOpen, Image as ImageIcon, Layers3, Loader2,
  Maximize, Maximize2, Minimize, ScanEye,
} from "lucide-react";
import { resolved } from "./api";
import Gallery from "./PresetLibrary";
import Inspector from "./Inspector";
import Viewport from "./Viewport";

function StructureLabel({ model }) {
  const kind = model.kind === "mmcif" ? "mmCIF" : model.map ? "MRC" : "PDB";
  const guide = model.map ? "Density" : model.sugars && !model.residues
    ? "DNA guide" : model.style ? "Style guide" : "Ribbon guide";
  return (
    <div className="specimen">
      <div className="pdb-label">
        <span>{kind}</span><b title={model.name}>{model.name.replace(/\.[^.]+$/, "")}</b>
      </div>
      <h2 title={model.title}>{model.title || "Structure"}</h2>
      <div className="guide-label">
        <i />{guide}<span>·</span>{model.map ? "Preset camera" : "Perspective"}
      </div>
    </div>
  );
}

function FigurePane({ figure, busy, comparison, expand, open }) {
  const [dimensions, setDimensions] = useState("");
  return (
    <div className="figure-pane">
      {figure ? (
        <>
          <div className="figure-label">
            <span title={figure.path}>{figure.path.split("/").at(-1)}</span>
            <small>{dimensions}</small>
            {comparison && (
              <button className="compare-action" onClick={() => open("compare")}>
                <ScanEye size={16} />Compare style
              </button>
            )}
          </div>
          <button className="figure-image" onClick={() => expand(figure.src)} title="Inspect full image">
            <img src={figure.src} alt="Rendered molecular figure" onLoad={({ currentTarget: img }) =>
              setDimensions(img.naturalWidth + " × " + img.naturalHeight)} />
            <Maximize2 size={17} />
          </button>
        </>
      ) : (
        <div className="stage-empty">
          {busy ? <Loader2 className="spin" /> : <ImageIcon size={28} />}
          <p>{busy ? "Rendering your figure…" : "Render a preview or figure to see it here."}</p>
        </div>
      )}
    </div>
  );
}

export default function RenderStudio({
  model, modelError, loading, recipe, presetName, gallery, camera,
  tab, setTab, open, notify, busy, render, changeRender,
  record, figure, comparison, expand,
}) {
  const [focus, setFocus] = useState(false);
  const { initialCam, cameraMode, setCameraMode, pose, dirty, mode, setMode } = camera;
  const [width, height] = recipe.render.resolution.map(resolved);
  const aspect = width / height;
  const focusLabel = focus ? "Exit focus mode" : "Focus mode";
  useEffect(() => {
    if (!focus) return;
    const exit = (e) => {
      if (e.key === "Escape" && !document.querySelector('[role="dialog"],[data-state="open"][role="listbox"]'))
        setFocus(false);
    };
    document.addEventListener("keydown", exit);
    return () => document.removeEventListener("keydown", exit);
  }, [focus]);
  return (
    <div className={"studio-grid" + (focus ? " focused" : "")}>
      <div className="center-column">
        <section className="view-card" aria-label="Viewport">
          <div className="view-label">
            {record && (
              <button className="render-job" aria-label="Run output"
                data-job={record.title} data-status={record.status}
                title={record.title + " · " + record.status + " · Run output"}
                onClick={() => open("output")}>
                {["Prepared", "Running"].includes(record.status)
                  ? <Loader2 size={16} className="spin" /> : <FolderOpen size={16} />}
                <span>{record.status === "Completed" ? "Run output" : record.status}</span>
              </button>
            )}
            <SegmentedControl.Root size="2" value={tab} onValueChange={setTab} aria-label="Viewport mode">
              <SegmentedControl.Item value="structure"><Box size={15} />3D view</SegmentedControl.Item>
              <SegmentedControl.Item value="figure"><ImageIcon size={15} />Figure</SegmentedControl.Item>
            </SegmentedControl.Root>
            <button className="view-expand" aria-label={focusLabel} title={focusLabel}
              aria-pressed={focus} onClick={() => setFocus(!focus)}>
              {focus ? <Minimize size={17} /> : <Maximize size={17} />}
            </button>
          </div>
          {tab === "structure" ? (
            <div className="stage-wrap" style={{ "--aspect": aspect }}>
              {!loading && model && <StructureLabel model={model} />}
              {!loading && model?.mesh && initialCam ? (
                <Viewport
                  model={model} cameraSpec={initialCam} aspect={aspect}
                  poseRef={pose} dirtyRef={dirty}
                  onEdit={() => {
                    dirty.current = true;
                    setCameraMode("view");
                  }}
                  onFocus={(name) => notify("Centered on " + name)}
                  mode={mode} setMode={setMode}
                />
              ) : (
                <div className="stage-empty" role="status">
                  {loading ? <Loader2 className="spin" /> : model?.map ? <Layers3 /> : <FileBox />}
                  <p>{loading ? "Reading coordinates…" : model?.map
                    ? "Density map · use the preset camera to render."
                    : modelError || "Import a structure to begin."}</p>
                </div>
              )}
            </div>
          ) : (
            <FigurePane {...{ figure, busy, comparison, expand, open }} />
          )}
        </section>
        <Gallery {...gallery} />
      </div>
      <Inspector
        {...{ model, recipe, cameraMode, setCameraMode, presetName, changeRender, open, render, loading, busy }}
        focalLength={(cameraMode === "view" && initialCam?.lens) || resolved(recipe.camera.lens)}
      />
    </div>
  );
}
