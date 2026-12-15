import { useEffect, useRef, useState } from "react";
import { Layers3, LayoutGrid, ChevronLeft, ChevronRight } from "lucide-react";
import { PresetCard, SelectField, SearchField } from "./controls";

export default function Gallery({
  items, library, setLibrary, group, setGroup, libraries,
  current, select, thumbs, full = false, onBrowse,
}) {
  const list = useRef();
  const [edges, setEdges] = useState({ first: true, last: false });
  const [category, setCategory] = useState("All presets");
  const [search, setSearch] = useState("");
  const names = Object.keys(libraries);
  const query = search.trim().toLowerCase();
  const filtered = items.filter((it) =>
    full
      ? (category === "All presets" || it.library === category) &&
        [it.name, it.library, it.group, it.id].some((s) => s.toLowerCase().includes(query))
      : it.library === library && (group === "all" || group === it.group));

  useEffect(() => {
    if (full) return;
    const strip = list.current;
    const update = () => setEdges({
      first: strip.scrollLeft < 2,
      last: strip.scrollWidth - strip.clientWidth - strip.scrollLeft < 2,
    });
    const reveal = () => {
      const card = strip.querySelector('[aria-pressed="true"]');
      if (card) card.scrollIntoView({ inline: "nearest", block: "nearest" });
      else strip.scrollLeft = 0;
      update();
    };
    const observer = new ResizeObserver(reveal);
    observer.observe(strip);
    strip.addEventListener("scroll", update);
    reveal();
    return () => {
      strip.removeEventListener("scroll", update);
      observer.disconnect();
    };
  }, [current, library, group, full]);

  return (
    <section className={"gallery" + (full ? " full-gallery" : "")} aria-label="Preset library">
      <div className="gallery-head">
        {!full && (
          <div className="section-title">
            <Layers3 size={18} /><h3>Preset library</h3>
            <span className="count">{items.length}</span>
          </div>
        )}
        <div className="lib-tabs" role="group" aria-label="Preset collections">
          {(full ? ["All presets", ...names] : names).map((name) => (
            <button key={name} aria-pressed={name === (full ? category : library)}
              onClick={() => {
                if (full) setCategory(name);
                else {
                  setLibrary(name);
                  setGroup("all");
                }
              }}>{name}</button>
          ))}
        </div>
        {full ? (
          <SearchField label="Search presets" placeholder="Search presets or series"
            autoFocus value={search} onChange={setSearch} />
        ) : (
          <div className="gallery-actions">
            <SelectField label="Preset series" value={group} onChange={setGroup}
              items={[["all", "All series"], ...Object.keys(libraries[library] || {})]} />
            <button className="browse" title="Browse all" aria-label="Browse all" onClick={onBrowse}>
              <LayoutGrid size={15} /><span>Browse all</span>
            </button>
            {[-1, 1].map((d) => (
              <button key={d} className="scroll-step" disabled={d < 0 ? edges.first : edges.last}
                aria-label={d < 0 ? "Previous presets" : "Next presets"}
                onClick={() => {
                  const el = list.current;
                  el.scrollBy({ left: d * el.clientWidth * 0.8 });
                }}>
                {d < 0 ? <ChevronLeft size={16} /> : <ChevronRight size={16} />}
              </button>
            ))}
          </div>
        )}
      </div>
      <div className="card-strip" ref={list}>
        {filtered.map((it) => (
          <PresetCard key={it.id} item={it} select={select} active={it.id === current}
            thumb={thumbs[it.id]} />
        ))}
        {filtered.length === 0 && <p className="no-results" role="status">No matching presets</p>}
      </div>
    </section>
  );
}
