import Sidebar, { navigation } from "./Navigation";
import Gallery from "./PresetLibrary";
import Inspector from "./Inspector";
import { useEffect, useMemo, useRef, useState } from "react";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { createRoot } from "react-dom/client";
import { Theme, Button, SegmentedControl } from "@radix-ui/themes";
import {
  Box,
  Layers3,
  Settings2,
  Upload,
  ChevronRight,
  Aperture,
  Image as ImageIcon,
  Square,
  Loader2,
  X,
  Maximize2,
  Grid2X2,
  FileBox,
} from "lucide-react";
import "@radix-ui/themes/styles.css";
import "@fontsource/dm-sans/latin-400.css";
import "@fontsource/dm-sans/latin-500.css";
import "@fontsource/dm-sans/latin-600.css";
import "@fontsource/dm-sans/latin-700.css";
import "@fontsource/barlow-condensed/latin-600.css";
import "./studio.css";
import { call, resolved } from "./api";
import { Editor, ImageViewer, ImportDialog, Modal, Settings } from "./controls";
import { History, RunPanel, Workflow } from "./Workflows";
import Viewport from "./Viewport";
function App() {
  const [boot, setBootstrap] = useState(null),
    [settings, setSettings] = useState(null),
    [page, setPage] = useState("render"),
    [modal, setModal] = useState(""),
    [problem, setProblem] = useState(""),
    [notice, setNotice] = useState("");
  const [recipe, setRecipe] = useState(null),
    [source, setSource] = useState({ value: "", kind: "auto", revision: 0 }),
    [model, setModel] = useState(null),
    [modelError, setModelError] = useState(""),
    [loading, setLoading] = useState(true),
    [initialCam, setInitialCamera] = useState(null),
    [cameraMode, setCameraMode] = useState("view"),
    [mode, setMode] = useState("orbit");
  const pose = useRef(null),
    dirty = useRef(false),
    previous = useRef(null);
  const [library, setLibrary] = useState("Basic modeling"),
    [group, setGroup] = useState("all"),
    [tab, setTab] = useState("structure");
  const [jobs, setJobs] = useState([]),
    [active, setActive] = useState(null),
    [job, setJob] = useState(null),
    [detail, setDetail] = useState(null),
    [artifact, setArtifact] = useState(null),
    [figure, setFigure] = useState(null),
    [large, setExpandedImage] = useState(null),
    [starting, setStarting] = useState(false);
  const [drafts, setDrafts] = useState({
    agent: { brief: "", rounds: 3, input: "" },
    mine: {
      url: "https://bradyajohnston.github.io/MolecularNodes/tutorials/importing.html",
      note: "",
      template: "hero_v1",
      input: "",
    },
    eval: { suite: "briefs_v1" },
  });
  const runningRef = useRef(false);
  runningRef.current = Boolean(active || starting);
  useEffect(() => {
    const listening = getCurrentWindow().onCloseRequested((event) => {
      if (runningRef.current) {
        event.preventDefault();
        setModal("closejob");
      }
    });
    return () => {
      listening.then((stop) => stop()).catch(() => {});
    };
  }, []);
  const fail = (e) => setProblem(e?.message || String(e));
  const busy = Boolean(active || starting);
  useEffect(() => {
    call("bootstrap")
      .then((b) => {
        setBootstrap(b);
        setSettings(b.settings);
        setRecipe(b.recipes.hero_v1);
        setDrafts((d) => ({ ...d, mine: { ...d.mine, note: b.note } }));
      })
      .catch(fail);
  }, []);
  const items = useMemo(
    () =>
      boot
        ? Object.entries(boot.libraries).flatMap(([library, groups]) =>
            Object.entries(groups).flatMap(([group, recipes]) =>
              Object.entries(recipes).map(([id, name]) => ({
                library,
                group,
                id,
                name,
              })),
            ),
          )
        : [],
    [boot],
  );
  const current = items.find((x) => x.id === recipe?.id);
  useEffect(() => {
    if (!boot) return;
    let alive = true,
      pending = false;
    const update = async () => {
      if (pending) return;
      pending = true;
      try {
        const s = await call("status");
        if (alive) {
          setJobs(s.jobs);
          setActive(s.active);
        }
      } catch (e) {
        if (alive) fail(e);
      } finally {
        pending = false;
      }
    };
    update();
    const i = setInterval(update, 1200);
    return () => {
      alive = false;
      clearInterval(i);
    };
  }, [boot, settings?.workspace]);
  const jobStatus = jobs.find((x) => x.id === job)?.status || "Prepared";
  useEffect(() => {
    if (!job) {
      setDetail(null);
      return;
    }
    let alive = true,
      poll;
    const update = async () => {
      try {
        const data = await call("inspect", { job });
        if (!alive) return;
        setDetail(data);
        if (["Prepared", "Running"].includes(data.record.status))
          poll = setTimeout(update, 900);
        else if (data.record.status === "Completed") {
          const imgs = data.files.filter((f) => f.endsWith(".png"));
          const path =
            imgs.find(
              (f) =>
                /(^|\/)(final\/)?render\.png$/.test(f) &&
                (!f.startsWith("run-") || f.includes("/final/")),
            ) ||
            imgs.find((f) => f === "preview.png") ||
            imgs.at(-1);
          if (path) {
            const r = await call("inspect", { job, artifact: path });
            if (alive) {
              setFigure(r.image);
              if (data.record.workflow === "render") setTab("figure");
            }
          }
        }
      } catch (e) {
        if (alive) fail(e);
      }
    };
    update();
    return () => {
      alive = false;
      clearTimeout(poll);
    };
  }, [job, jobStatus]);
  const selectionKey = recipe
    ? JSON.stringify([
        recipe.id,
        recipe.data,
        recipe.camera,
        recipe.represent,
        recipe.render.resolution,
      ])
    : "";
  useEffect(() => {
    if (!recipe || !boot) return;
    let alive = true;
    setLoading(true);
    setModelError("");
    let key;
    call("structure", {
      value: source.value,
      kind: source.kind === "auto" ? null : source.kind,
      recipe,
    })
      .then((m) => {
        if (!alive) return;
        key = JSON.stringify([
          m.path,
          m.version,
          recipe.data.model,
          recipe.data.chain,
          recipe.data.altloc,
        ]);
        if (m.dnaOnly && recipe.represent.project !== "dna_rails") {
          const dna = structuredClone(boot.recipes.bj_dna_v1);
          dna.data = { ...recipe.data, source: m.kind };
          setRecipe(dna);
          setLibrary("Brady Johnston");
          setGroup("all");
          return;
        }
        const keep = key === previous.current && dirty.current && pose.current;
        setInitialCamera(
          keep
            ? { ...m.camera, ...structuredClone(pose.current) }
            : m.camera || null,
        );
        if (!keep) dirty.current = false;
        previous.current = key;
        setModel(m);
        setLoading(false);
      })
      .catch((e) => {
        if (alive) {
          setModelError(String(e));
          setModel(null);
          setInitialCamera(null);
          setLoading(false);
          pose.current = null;
        }
      });
    return () => {
      alive = false;
    };
  }, [source, selectionKey, boot]);
  useEffect(() => {
    if (!notice) return;
    const i = setTimeout(() => setNotice(""), 3400);
    return () => clearTimeout(i);
  }, [notice]);
  const select = (item) => {
    const next = structuredClone(boot.recipes[item.id]),
      wasMap = recipe.data.source === "map",
      isMap = next.data.source === "map";
    if (isMap !== wasMap) {
      setSource({ value: "", kind: "auto", revision: source.revision + 1 });
      dirty.current = false;
    } else if (!isMap) {
      next.data = { ...recipe.data };
      if (!source.value && model?.path)
        setSource({ ...source, value: model.path });
    }
    if (!next.render.contact_shadow) next.render.engine = recipe.render.engine;
    next.render.device =
      next.render.engine === "cycles" ? recipe.render.device || "auto" : "auto";
    const samples = resolved(recipe.render.samples);
    if (typeof next.render.samples === "number") next.render.samples = samples;
    else
      next.render.samples.value = Math.min(
        next.render.samples.max,
        Math.max(next.render.samples.min, samples),
      );
    setRecipe(next);
    setTab("structure");
    if (modal === "library") setModal("");
  };
  function importStructure(value, kind) {
    const isMap =
      kind === "map" || /\.(map|mrc)$/i.test(value) || /^EMD-/i.test(value);
    if (isMap !== (recipe.data.source === "map")) {
      setRecipe(
        structuredClone(boot.recipes[isMap ? "density_model_v1" : "hero_v1"]),
      );
      setLibrary("Basic modeling");
      setGroup("all");
    }
    dirty.current = false;
    previous.current = null;
    setSource({
      value,
      kind: isMap ? "map" : kind,
      revision: source.revision + 1,
    });
    setTab("structure");
  }
  function changeRender(field, value) {
    const next = structuredClone(recipe);
    if (typeof next.render[field] === "object" && "value" in next.render[field])
      next.render[field].value = value;
    else next.render[field] = value;
    if (field === "engine" && value !== "cycles") next.render.device = "auto";
    setRecipe(next);
  }
  async function start(workflow, fields, version) {
    if (busy) return;
    setStarting(true);
    try {
      const j = await call("start", { workflow, fields, version });
      setJob(j);
      setArtifact(null);
      setFigure(null);
      setActive(j);
      setNotice("Job started");
      const s = await call("status");
      setJobs(s.jobs);
      setActive(s.active);
    } catch (e) {
      fail(e);
    } finally {
      setStarting(false);
    }
  }
  function render(preview) {
    const r = structuredClone(recipe),
      view = cameraMode === "view" && !model.map;
    if (view) {
      if (!pose.current) return;
      delete r.camera.roll;
      Object.assign(r.camera, structuredClone(pose.current));
      r.constraints.no_clipping = false;
    }
    start(
      "render",
      {
        recipe: r,
        input: model.path,
        source: model.kind,
        device: r.render.device || "auto",
        preview,
      },
      model.version,
    );
  }
  const inspect = (f) =>
    call("inspect", { job, artifact: f })
      .then((result) => setArtifact({ ...result, path: f }))
      .catch(fail);
  const changePage = (p) => {
    setPage(p);
    if (p === "history" && !job && jobs.length) setJob(jobs[0].id);
  };
  const gallery = {
    items,
    library,
    setLibrary: setLibrary,
    group,
    setGroup: setGroup,
    libraries: boot?.libraries || {},
    current: recipe?.id,
    select,
    thumbs: boot?.thumbnails || {},
    onBrowse: () => setModal("library"),
  };
  const res = recipe?.render.resolution || [1920, 1080],
    label = navigation.find((v) => v[0] === page)[1];
  return (
    <Theme accentColor="teal" grayColor="slate" radius="medium" scaling="100%">
      <div className="app-layout">
        <Sidebar
          page={page}
          setPage={changePage}
          settings={settings}
          open={() => setModal("settings")}
        />
        <main className="main">
          <header className="topbar">
            <div className="breadcrumb">
              <Grid2X2 size={15} />
              <span>Workspace</span>
              <ChevronRight size={13} />
              <b>{label}</b>
            </div>
            <div className="topright">
              {active ? (
                <button
                  className="text-button"
                  onClick={() => call("cancel").catch(fail)}
                >
                  <Square size={13} />
                  Cancel job
                </button>
              ) : (
                <span className="runtime">
                  <i />
                  Local engine
                </span>
              )}
              <button
                className="toolbar-settings"
                aria-label="Workspace settings"
                onClick={() => setModal("settings")}
              >
                <Settings2 size={17} />
              </button>
            </div>
          </header>
          <div className="main-scroll">
            {!boot || !recipe ? (
              <div className="blank">
                <Loader2 className="spin" />
                Opening workspace…
              </div>
            ) : (
              <>
                <div className="page-heading">
                  <div>
                    <h1>{label}</h1>
                  </div>
                  {page === "render" && (
                    <div className="head-actions">
                      <Button
                        variant="outline"
                        onClick={() => setModal("import")}
                      >
                        <Upload size={15} />
                        Import structure
                      </Button>
                      <Button
                        disabled={busy || loading || !model}
                        onClick={() => render(false)}
                      >
                        <Aperture size={17} />
                        Render figure
                      </Button>
                    </div>
                  )}
                </div>
                {page === "render" ? (
                  <div className="studio-grid">
                    <div className="center-column">
                      <section className="view-card">
                        <div className="view-label">
                          <div className="section-title">
                            <Box size={17} />
                            <b>Viewport</b>
                          </div>
                          <SegmentedControl.Root
                            size="1"
                            value={tab}
                            onValueChange={setTab}
                          >
                            <SegmentedControl.Item value="structure">
                              <Box size={13} />
                              3D view
                            </SegmentedControl.Item>
                            <SegmentedControl.Item value="figure">
                              <ImageIcon size={13} />
                              Figure
                            </SegmentedControl.Item>
                          </SegmentedControl.Root>
                        </div>
                        {tab === "structure" ? (
                          <>
                            <div
                              className="stage-wrap"
                              style={{ "--aspect": res[0] / res[1] }}
                            >
                              <div className="specimen">
                                <span className="pdb-label">
                                  {model?.kind === "mmcif"
                                    ? "mmCIF"
                                    : model?.map
                                      ? "MRC"
                                      : "PDB"}{" "}
                                  <b>
                                    {model?.name?.replace(/\.[^.]+$/, "") ||
                                      "—"}
                                  </b>
                                </span>
                                <h2>
                                  {loading
                                    ? "Loading structure"
                                    : model?.title || "Structure"}
                                </h2>
                              </div>
                              {!loading && model?.mesh && initialCam ? (
                                <Viewport
                                  model={model}
                                  cameraSpec={initialCam}
                                  aspect={res[0] / res[1]}
                                  poseRef={pose}
                                  dirtyRef={dirty}
                                  onEdit={() => {
                                    dirty.current = true;
                                    setCameraMode("view");
                                  }}
                                  onFocus={(name) =>
                                    setNotice("Centered on " + name)
                                  }
                                  mode={mode}
                                  setMode={setMode}
                                />
                              ) : (
                                <div className="stage-empty">
                                  {loading ? (
                                    <Loader2 className="spin" />
                                  ) : model?.map ? (
                                    <Layers3 />
                                  ) : (
                                    <FileBox />
                                  )}
                                  <p>
                                    {loading
                                      ? "Reading coordinates…"
                                      : model?.map
                                        ? "Density map · use the preset camera to render."
                                        : modelError ||
                                          "Import a structure to begin."}
                                  </p>
                                </div>
                              )}
                            </div>
                            <div className="view-footer">
                              <span>
                                <i />
                                {model?.map
                                  ? "Density"
                                  : model?.sugars && !model.residues
                                    ? "DNA guide"
                                    : "Ribbon guide"}
                              </span>
                              <span>
                                {model?.map
                                  ? "Preset camera"
                                  : "Drag to orbit · Scroll to zoom"}
                              </span>
                            </div>
                          </>
                        ) : (
                          <div className="figure-pane">
                            {figure ? (
                              <button
                                onClick={() => setExpandedImage(figure)}
                                title="Inspect full image"
                              >
                                <img
                                  src={figure}
                                  alt="Rendered molecular figure"
                                />
                                <Maximize2 size={17} />
                              </button>
                            ) : (
                              <div>
                                <ImageIcon size={27} />
                                <p>
                                  {active
                                    ? "Rendering your figure…"
                                    : "Render a preview or figure to see it here."}
                                </p>
                              </div>
                            )}
                          </div>
                        )}
                      </section>
                      <Gallery {...gallery} />
                      {job && (
                        <RunPanel
                          detail={detail}
                          job={job}
                          inspect={inspect}
                          artifact={artifact}
                          showArtifact={setExpandedImage}
                          fail={fail}
                        />
                      )}
                    </div>
                    <Inspector
                      model={model}
                      recipe={recipe}
                      cameraMode={cameraMode}
                      setCameraMode={setCameraMode}
                      focalLength={
                        (cameraMode === "view" && initialCam?.lens) ||
                        resolved(recipe.camera.lens)
                      }
                      presetName={current?.name || recipe.id}
                      changeRender={changeRender}
                      open={setModal}
                      preview={() => render(true)}
                      disabled={busy || loading || !model}
                    />
                  </div>
                ) : (
                  <div className="other-grid">
                    {page === "history" ? (
                      <History
                        jobs={jobs}
                        selected={job}
                        onSelect={(j) => {
                          setJob(j);
                          setArtifact(null);
                        }}
                      />
                    ) : (
                      <Workflow
                        page={page}
                        boot={boot}
                        settings={settings}
                        drafts={drafts}
                        setDrafts={setDrafts}
                        openSettings={() => setModal("settings")}
                        start={start}
                        busy={busy}
                      />
                    )}
                    {job && (
                      <RunPanel
                        detail={detail}
                        job={job}
                        inspect={inspect}
                        artifact={artifact}
                        showArtifact={setExpandedImage}
                        fail={fail}
                      />
                    )}
                  </div>
                )}
              </>
            )}
          </div>
        </main>
      </div>
      {modal === "closejob" && (
        <Modal
          title="Close Studio during a job?"
          open
          onClose={() => setModal("")}
        >
          <p>The active Blender job will be cancelled.</p>
          <div className="modal-actions">
            <Button variant="soft" onClick={() => setModal("")}>
              Keep working
            </Button>
            <Button
              onClick={async () => {
                try {
                  await call("cancel");
                  await getCurrentWindow().destroy();
                } catch (e) {
                  fail(e);
                }
              }}
            >
              Cancel job and close
            </Button>
          </div>
        </Modal>
      )}
      {modal === "import" && (
        <ImportDialog
          initial={source.value}
          onClose={() => setModal("")}
          onApply={importStructure}
        />
      )}
      {modal === "settings" && settings && (
        <Settings
          settings={settings}
          blender={boot.blender}
          endpoints={boot.model_endpoints}
          onClose={() => setModal("")}
          onSave={(s) => {
            setSettings(s);
            if (s.workspace !== settings.workspace) {
              setJob(null);
              setDetail(null);
              setFigure(null);
            }
            setNotice("Settings saved");
          }}
          fail={fail}
        />
      )}
      {modal === "editor" && (
        <Editor
          recipe={recipe}
          onApply={(r) => {
            setRecipe(r);
            setTab("structure");
          }}
          onClose={() => setModal("")}
          fail={fail}
        />
      )}
      {modal === "library" && (
        <Modal title="Browse presets" open onClose={() => setModal("")} wide>
          <Gallery {...gallery} full />
        </Modal>
      )}
      {large && (
        <ImageViewer image={large} onClose={() => setExpandedImage(null)} />
      )}
      {(problem || notice) && (
        <div
          className={"toast " + (problem ? "error" : "")}
          role={problem ? "alert" : "status"}
        >
          {problem || notice}
          <button
            aria-label="Dismiss"
            onClick={() => {
              setProblem("");
              setNotice("");
            }}
          >
            <X size={14} />
          </button>
        </div>
      )}
    </Theme>
  );
}
createRoot(document.getElementById("root")).render(<App />);
