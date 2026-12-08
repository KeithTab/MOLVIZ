import { Button } from "@radix-ui/themes";
import {
  Play,
  ChevronRight,
  Clock3,
  File,
  FolderOpen,
  Box,
  FileImage,
  SlidersHorizontal,
} from "lucide-react";
import { Field, PathField, SelectField } from "./controls";
import { structureFiles, call } from "./api";

const descriptions = {
  agent: "Describe the figure you want to render.",
  mine: "Turn a documented technique into a candidate recipe.",
  eval: "Run the project's rendering and scientific checks.",
};
export function Workflow({
  page,
  boot,
  drafts,
  setDrafts,
  settings,
  openSettings,
  start,
  busy,
}) {
  const d = drafts[page],
    set = (k, v) => setDrafts({ ...drafts, [page]: { ...d, [k]: v } });
  return (
    <section className="work-panel">
      <div className="work-intro">
        <p>{descriptions[page]}</p>
      </div>
      {page === "agent" && (
        <>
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
            onChange={(v) => set("input", v)}
          />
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
            <span>{settings.models.planner?.model || "Local rules"}</span>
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
        <Button
          disabled={busy}
          onClick={() =>
            start(page, {
              ...d,
              ...(page === "agent" ? { models: settings.models } : {}),
            })
          }
        >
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
  return (
    <div className="work-panel history">
      <h3>Workspace jobs</h3>
      {jobs.length === 0 ? (
        <p className="muted">Completed and active jobs will appear here.</p>
      ) : (
        jobs.map((j) => (
          <button
            key={j.id}
            className={"history-entry " + (selected === j.id ? "current" : "")}
            onClick={() => onSelect(j.id)}
          >
            <Clock3 size={17} />
            <span>
              <b>{j.title}</b>
              <small>{new Date(j.started).toLocaleString()}</small>
            </span>
            <em className={"status " + j.status}>{j.status}</em>
            <ChevronRight size={15} />
          </button>
        ))
      )}
    </div>
  );
}
export function RunPanel({
  detail,
  job,
  inspect,
  artifact,
  showArtifact,
  fail,
}) {
  if (!detail) return null;
  return (
    <section className="run-panel">
      <div className="row-title">
        <h3>Run output</h3>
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
      {artifact?.path && (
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
