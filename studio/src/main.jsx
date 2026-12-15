import Navigation, { navigation } from "./Navigation";
import Gallery from "./PresetLibrary";
import RenderStudio from "./RenderStudio";
import StyleLab, { CompareStyle } from "./StyleLab";
import { useEffect, useMemo, useRef, useState } from "react";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { createRoot } from "react-dom/client";
import { Theme, Button } from "@radix-ui/themes";
import { Loader2, FolderOpen, X, CircleCheck, CircleAlert } from "lucide-react";
import "@radix-ui/themes/styles.css";
import "@fontsource/dm-sans/latin-400.css";
import "@fontsource/dm-sans/latin-500.css";
import "@fontsource/dm-sans/latin-600.css";
import "@fontsource/dm-sans/latin-700.css";
import "./studio.css";
import "./workspace.css";
import "./lab.css";
import { call, resolved } from "./api";
import { Editor, ImageViewer, ImportDialog, Modal, Settings } from "./controls";
import { History, RunPanel, Workflow } from "./Workflows";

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
    [comparison, setComparison] = useState(null),
    [lastReference, setLastReference] = useState(null),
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
      } else {
        root.unmount();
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
              setFigure({ src: r.image, path });
              setComparison(r.comparison || null);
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
        recipe.design,
        recipe.design && recipe.stage,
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
    if (modal === "library") {
      setLibrary(item.library);
      setGroup("all");
      setModal("");
    }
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
    setPage("render");
    setTab("structure");
  }
  function changeRender(field, value) {
    const next = structuredClone(recipe);
    if (typeof next.render[field] === "object" && "value" in next.render[field])
      next.render[field].value = value;
    else next.render[field] = value;
    if (field === "engine" && value !== "cycles") next.render.device = "auto";
    if (field === "resolution") setTab("structure");
    setRecipe(next);
  }
  async function start(workflow, fields, version) {
    if (busy) return;
    setStarting(true);
    try {
      const j = await call("start", { workflow, fields, version });
      setDetail(null);
      setJob(j);
      setArtifact(null);
      setFigure(null);
      setComparison(null);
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
  async function applyArtifact({ text, source: recorded }, current = false) {
    try {
      const next = await call("recipe", { recipe: JSON.parse(text) });
      if (current) {
        if (!model || !!model.map !== (next.data.source === "map"))
          throw Error("Load a compatible input before applying this style.");
        next.data = structuredClone(recipe.data);
        if (!model.map && pose.current) dirty.current = true;
        setSource({ value: model.path, kind: model.kind, revision: source.revision + 1 });
      } else {
        if (!recorded) throw Error("Original input missing or changed. Import it and apply the style to the current input.");
        previous.current = null;
        dirty.current = false;
        setSource({ value: recorded, kind: next.data.source, revision: source.revision + 1 });
      }
      setCameraMode("view");
      setRecipe(next);
      setPage("render");
      setTab("structure");
      setModal("");
      setNotice("Recipe loaded into Render studio");
    } catch (e) { fail(e); }
  }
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
  const [, label, PageIcon] = navigation.find(([id]) => id === page);
  const output = job && (
    <RunPanel
      detail={detail}
      job={job}
      inspect={inspect}
      applyRecipe={applyArtifact}
      artifact={artifact}
      showArtifact={setExpandedImage}
      fail={fail}
      inDialog={page === "render"}
    />
  );
  return (
    <Theme accentColor="iris" grayColor="slate" radius="medium" scaling="100%">
      <div className="app-layout">
        <Navigation
          page={page}
          setPage={changePage}
          active={active}
          open={setModal}
          ready={!!boot && !!recipe}
          cancel={() => call("cancel").catch(fail)}
        />
        <main aria-label={label}>
          {!boot || !recipe ? (
            <div className="blank"><Loader2 className="spin" />Opening workspace…</div>
          ) : page === "render" ? (
            <RenderStudio
              model={model}
              loading={loading}
              modelError={modelError}
              recipe={recipe}
              presetName={current?.name || (recipe.design ? "Custom composition" : recipe.id)}
              gallery={gallery}
              camera={{ initialCam, cameraMode, setCameraMode, pose, dirty, mode, setMode }}
              tab={tab}
              setTab={setTab}
              open={setModal}
              notify={setNotice}
              busy={busy}
              render={render}
              changeRender={changeRender}
              record={job && detail?.record}
              figure={figure}
              comparison={comparison}
              expand={setExpandedImage}
            />
          ) : (
            <div className="workflow-page">
              <div className="page-heading">
                <PageIcon size={25} /><h1>{label}</h1>
              </div>
              <div className="other-grid">
                {page === "history" ? (
                  <History
                    jobs={jobs}
                    selected={job}
                    onSelect={(j) => {
                      if (job === j) return;
                      setDetail(null);
                      setJob(j);
                      setArtifact(null);
                      setFigure(null);
                      setComparison(null);
                    }}
                  />
                ) : (
                  <Workflow
                    page={page}
                    model={model}
                    settings={settings}
                    drafts={drafts}
                    setDrafts={setDrafts}
                    openSettings={() => setModal("settings")}
                    start={start}
                    busy={busy}
                  />
                )}
                {output || (
                  <div className="work-placeholder">
                    <FolderOpen size={28} />
                    <h3>Run output</h3>
                    <p>{page === "history"
                      ? "Select a job to inspect its files and log."
                      : "Your files and log will appear here when you start a run."}</p>
                    {jobs.length > 0 && page !== "history" && (
                      <Button variant="soft" onClick={() => changePage("history")}>
                        View run history
                      </Button>
                    )}
                  </div>
                )}
              </div>
            </div>
          )}
        </main>
      </div>
      {modal === "output" && (
        <Modal title="Run output" wide open onClose={() => setModal("")}>
          {output}
        </Modal>
      )}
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
                  root.unmount();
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
      {modal === "compare" && figure && comparison && (
        <CompareStyle comparison={comparison} figure={figure.src}
          reference={[lastReference, drafts.agent.selected].find(
            (ref) => ref?.profile.sha256 === comparison.reference.sha256)}
          onClose={() => setModal("")} />
      )}
      {modal === "style" && model && (
        <StyleLab recipe={recipe} model={model} spec={boot.composition} settings={settings}
          camera={cameraMode === "view" && dirty.current ? pose.current : null}
          onClose={() => setModal("")}
          onApply={(next, newPose, ref) => {
            if (ref) setLastReference(ref);
            if (newPose) {
              pose.current = newPose;
              dirty.current = true;
              setCameraMode("view");
            }
            setSource({ value: model.path, kind: model.kind, revision: source.revision + 1 });
            setRecipe(next);
            setTab("structure");
            setModal("");
            setNotice("Design applied");
          }} />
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
        <Modal title="Browse presets" open onClose={() => setModal("")} wide className="preset-dialog">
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
          {problem ? <CircleAlert size={16} /> : <CircleCheck size={16} />}
          <span>{problem || notice}</span>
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
const root = createRoot(document.getElementById("root"));
root.render(<App />);
