import { useState } from "react";
import { Button } from "@radix-ui/themes";
import {
  Play,
  ChevronRight,
  File,
  FolderOpen,
  Box,
  FileImage,
  SlidersHorizontal,
} from "lucide-react";
import { Field, PathField, SelectField, SearchField } from "./controls";
import { structureFiles, call } from "./api";
import ReferenceField, { Slider } from "./ReferenceField";
import { navigation } from "./Navigation";

const descriptions = {
  agent: "Describe the figure you want to render.",
  mine: "Turn a documented technique into a candidate recipe.",
  eval: "Run the project's rendering and scientific checks.",
};
export function Workflow({
  page,
  model,
  drafts,
  setDrafts,
  settings,
  openSettings,
  start,
  busy,
}) {
  const d = drafts[page],
    patch = (fields) => setDrafts((prev) => ({ ...prev, [page]: { ...prev[page], ...fields } })),
    set = (k, v) => patch({ [k]: v });
  return (
    <section className="work-panel">
      <div className="work-intro">
        <p>{descriptions[page]}</p>
      </div>
      {page === "agent" && (
        <>
          <Field label="Planning mode">
            <SelectField label="Planning mode" value={d.compose ? "compose" : "presets"}
              items={[["presets", "Search presets"], ["compose", "Free composition · reference image"]]}
              onChange={(v) => patch({ compose: v === "compose", local: v === "compose",
                selected: null, send_reference: false, strength: 1 })} />
          </Field>
          <Field label="Figure brief">
            <textarea
              rows="5"
              placeholder="Show the ligand in 1MBO with element colors…"
              value={d.brief}
              onChange={(e) => set("brief", e.target.value)}
            />
          </Field>
          <PathField
            label="Structure or accession"
            extensions={structureFiles}
            value={d.input}
            current={model}
            onChange={(v) => patch({ input: v, ...(v === model?.path && { source: model.kind }) })}
          />
          {d.compose && (
            <div className="planner-reference">
              <ReferenceField reference={d.selected}
                onLoading={(v) => set("analyzing", v)}
                onChange={(selected) => patch({ selected, send_reference: false })} />
              {d.selected && (
                <Slider label="Strength" min={1} max={100} step={1} unit="%"
                  value={d.strength * 100} change={(v) => set("strength", v / 100)} />
              )}
              {(settings.models.planner || settings.models.critic) &&
                <label className="lab-option"><input type="checkbox" checked={!d.local}
                  onChange={(e) => patch({local: !e.target.checked, send_reference: false})} />
                  Use configured models for planning or preview review</label>}
              {settings.models.planner && d.selected && !d.local &&
                <label className="lab-option"><input type="checkbox" checked={!!d.send_reference}
                  onChange={(e) => set("send_reference", e.target.checked)} />
                  Send a reference thumbnail to the planner</label>}
              <p className="lab-hint">{d.local ? "Local only. Reference matching uses color and lighting measurements." :
                "The selected services receive the brief and design. A configured critic receives rendered previews."}</p>
            </div>
          )}
          <div className="two-fields">
            <Field label="Maximum rounds">
              <input
                type="number"
                min="1"
                max="3"
                value={d.rounds}
                onChange={(e) => set("rounds", Number(e.target.value))}
              />
            </Field>
            <Field label="Source format">
              <SelectField
                label="Source format"
                value={d.source || "auto"}
                onChange={(v) => set("source", v === "auto" ? null : v)}
                items={[
                  ["auto", "Automatic"],
                  ["pdb", "PDB"],
                  ["mmcif", "mmCIF"],
                  ["map", "Density map"],
                ]}
              />
            </Field>
          </div>
          <button
            className="setting-link"
            aria-label="Model services"
            onClick={openSettings}
          >
            <SlidersHorizontal size={16} /> Model services{" "}
            <span>
              {settings.models.planner?.follow_latest
                ? "Newest dated model"
                : settings.models.planner?.model || "Local rules"}
            </span>
          </button>
        </>
      )}
      {page === "mine" && (
        <>
          <PathField
            label="Method note"
            extensions={["md", "txt"]}
            value={d.note}
            onChange={(v) => set("note", v)}
          />
          <Field label="Tutorial source URL">
            <input value={d.url} onChange={(e) => set("url", e.target.value)} />
          </Field>
          <PathField
            label="Template recipe ID or file"
            value={d.template}
            extensions={["json"]}
            onChange={(v) => set("template", v)}
          />
          <PathField
            label="Structure or accession"
            value={d.input}
            current={model}
            extensions={structureFiles}
            onChange={(v) => set("input", v)}
          />
        </>
      )}
      {page === "eval" && (
        <>
          <Field label="Evaluation suite">
            <SelectField
              label="Evaluation suite"
              value={d.suite}
              onChange={(v) => set("suite", v)}
              items={[
                ["briefs_v1", "Recipe regression"],
                ["composition_v2", "Composition regression"],
                ["first_pass", "First-pass review"],
                ["agent_briefs", "Bilingual retrieval"],
              ]}
            />
          </Field>
          {d.suite === "first_pass" &&
            [
              ["briefs", "Assignments"],
              ["reviews", "Primary scorecards"],
              ["human-reviews", "Human scorecards"],
            ].map(([k, l]) => (
              <PathField
                key={k}
                label={l}
                extensions={["json"]}
                value={d[k]}
                onChange={(v) => set(k, v)}
              />
            ))}
        </>
      )}
      <div className="modal-actions">
        <Button disabled={busy || d.analyzing} onClick={() => {
          const { selected, ...fields } = d;
          start(page, selected ? { ...fields, reference: selected.path, fingerprint: selected.profile.sha256 } : fields);
        }}>
          <Play size={15} />
          Run{" "}
          {page === "agent"
            ? "planner"
            : page === "mine"
              ? "mining"
              : "evaluation"}
        </Button>
      </div>
    </section>
  );
}
export function History({ jobs, selected, onSelect }) {
  const [query, setQuery] = useState("");
  const filtered = jobs.filter((j) =>
    [j.title, j.status, navigation.find(([id]) => id === j.workflow)?.[1]]
      .join(" ").toLowerCase().includes(query.trim().toLowerCase()));
  return (
    <div className="work-panel history">
      <div className="section-title">
        <h3>Workspace jobs</h3>
        <span className="count">{jobs.length}</span>
      </div>
      {jobs.length === 0 ? (
        <p className="muted">Completed and active jobs will appear here.</p>
      ) : (
        <>
          <SearchField label="Search jobs" placeholder="Filter by name, workflow or status"
            value={query} onChange={setQuery} />
          <div className="job-list">
            {filtered.map((j) => {
              const [, label, Icon] = navigation.find(([id]) => id === j.workflow);
              return (
                <button key={j.id} title={label + " · " + j.title} aria-current={selected === j.id}
                  className="history-entry" onClick={() => onSelect(j.id)}>
                  <Icon size={17} />
                  <span>
                    <b>{j.title}</b>
                    <small>{label} · {new Date(j.started).toLocaleString()}</small>
                  </span>
                  <em className={"status " + j.status}>{j.status}</em>
                  <ChevronRight size={15} />
                </button>
              );
            })}
            {!filtered.length && <p className="no-results">No matching jobs</p>}
          </div>
        </>
      )}
    </div>
  );
}
export function RunPanel({
  detail,
  job,
  inspect,
  applyRecipe,
  artifact,
  showArtifact,
  fail,
  inDialog,
}) {
  if (!detail) return null;
  return (
    <section className="run-panel">
      <div className="row-title">
        <h3>{inDialog ? "Job details" : "Run output"}</h3>
        <button
          className="text-button"
          onClick={() => call("inspect", { job, action: "folder" }).catch(fail)}
        >
          <FolderOpen size={14} />
          Open folder
        </button>
      </div>
      <div className="output-summary">
        <b>{detail.record.title}</b>
        <em className={"status " + detail.record.status}>
          {detail.record.status}
        </em>
      </div>
      {detail.files.length > 0 && (
        <div className="files-list">
          {detail.files.map((f) => (
            <button
              key={f}
              aria-pressed={artifact?.path === f}
              onClick={() =>
                f.endsWith(".blend")
                  ? call("inspect", {
                      job,
                      artifact: f,
                      action: "blender",
                    }).catch(fail)
                  : inspect(f)
              }
            >
              {f.endsWith(".png") ? (
                <FileImage size={14} />
              ) : f.endsWith(".blend") ? (
                <Box size={14} />
              ) : (
                <File size={14} />
              )}
              <span>{f}</span>
            </button>
          ))}
        </div>
      )}
      {artifact?.path && !artifact.path.endsWith(".py") && (
        <button
          className="text-button"
          onClick={() =>
            call("inspect", {
              job,
              artifact: artifact.path,
              action: "open",
            }).catch(fail)
          }
        >
          <File size={13} />
          Open file
        </button>
      )}
      {artifact?.text && artifact.path.split("/").at(-1) === "recipe.json" && (
        <div className="lab-flex">
          <Button variant="soft" onClick={() => applyRecipe(artifact)}>Use recipe in studio</Button>
          <button className="text-button" onClick={() => applyRecipe(artifact, true)}>Apply style to current input</button>
        </div>
      )}
      {artifact?.text && <pre>{artifact.text}</pre>}
      {artifact?.image && (
        <button
          className="artifact-thumb"
          onClick={() => showArtifact(artifact.image)}
        >
          <img alt="Selected rendered figure" src={artifact.image} />
        </button>
      )}
      {detail.log && (
        <details>
          <summary>Console log</summary>
          <pre>{detail.log}</pre>
        </details>
      )}
    </section>
  );
}
