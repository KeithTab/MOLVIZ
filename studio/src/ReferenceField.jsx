import { useEffect, useRef, useState } from "react";
import { FolderOpen, ImagePlus, Loader2, X } from "lucide-react";
import { call, choose } from "./api";

export function Swatches({ colors }) {
  return (
    <div className="lab-swatches">
      {colors.map((color, index) => (
        <span key={index} style={{ backgroundColor: color }} title={color} />
      ))}
    </div>
  );
}

export function Slider({ label, value, min = 0, max = 1, step = 0.01, unit = "", change }) {
  return (
    <label className="lab-slider">
      <span>{label}</span>
      <input type="range" aria-label={label} min={min} max={max} step={step}
        value={value} onChange={(e) => change(Number(e.target.value))} />
      <output>{Number(value.toFixed(3))}{unit}</output>
    </label>
  );
}

export default function ReferenceField({ reference, onChange, onLoading }) {
  const [path, setPath] = useState(""), [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const active = useRef(true);
  useEffect(() => () => { active.current = false; }, []);
  async function analyze(input) {
    if (busy) return;
    setBusy(true);
    onLoading?.(true);
    setError("");
    try {
      const selected = input || await choose("Choose a style reference", ["png", "jpg", "jpeg", "webp"]);
      if (!selected) return;
      const result = await call("reference", { path: selected });
      if (active.current) {
        onChange({ path: selected, ...result });
        setPath("");
      }
    } catch (e) {
      if (active.current) setError(String(e));
    } finally {
      setBusy(false);
      onLoading?.(false);
    }
  }
  return (
    <div className="lab-reference">
      {reference ? (
        <div className="lab-source">
          <img src={reference.image} alt="Selected visual reference" />
          <div>
            <b title={reference.path}>{reference.path.split("/").at(-1)}</b>
            <Swatches colors={reference.profile.palette} />
            <small>{Math.round(reference.profile.contrast * 100)}% contrast · {Math.round(reference.profile.highlight * 100)}% highlight</small>
          </div>
          <button className="icon-only" aria-label="Remove reference" onClick={() => onChange(null)}>
            <X size={15} />
          </button>
        </div>
      ) : (
        <>
          <button className="lab-drop" onClick={() => analyze()} disabled={busy}>
            {busy ? <Loader2 size={19} className="spin" /> : <ImagePlus size={20} />}
            <span><b>{busy ? "Analyzing locally…" : "Choose reference image"}</b>
            <small>PNG, JPEG or WebP · up to 24 MiB</small></span>
            <FolderOpen size={15} />
          </button>
          <details className="lab-path">
            <summary>Use a file path</summary>
            <div className="input-pair">
              <input aria-label="Reference image path" value={path}
                onKeyDown={(e) => { if (e.key === "Enter" && path.trim()) analyze(path.trim()); }}
                onChange={(e) => setPath(e.target.value)} />
              <button disabled={!path.trim() || busy} onClick={() => analyze(path.trim())}>Analyze</button>
            </div>
          </details>
        </>
      )}
      {error && <p className="lab-error" role="alert">{error}</p>}
    </div>
  );
}
