import { useRef } from "react";
import { Layers3, ArrowUpRight, ChevronLeft, ChevronRight } from "lucide-react";
import { PresetCard, SelectField } from "./controls";
export default function Gallery({
  items,
  library,
  setLibrary,
  group,
  setGroup,
  libraries,
  current,
  select,
  thumbs,
  full = false,
  onBrowse,
}) {
  const list = useRef();
  const filtered = items.filter(
    (it) => it.library === library && (group === "all" || group === it.group),
  );
  return (
    <section className={"gallery " + (full ? "full-gallery" : "")}>
      <div className="row-title">
        <div className="section-title">
          <Layers3 size={18} />
          <h3>Preset library</h3>
          <span className="count">{items.length}</span>
        </div>
        {!full && (
          <button className="text-button" onClick={onBrowse}>
            Browse all <ArrowUpRight size={14} />
          </button>
        )}
      </div>
      <div className="gallery-filters">
        <div className="lib-tabs">
          {Object.keys(libraries).map((name) => (
            <button
              key={name}
              className={name === library ? "active" : ""}
              onClick={() => {
                setLibrary(name);
                setGroup("all");
                list.current?.scrollTo({ left: 0 });
              }}
            >
              {name}
            </button>
          ))}
        </div>
        <SelectField
          label="Preset series"
          value={group}
          onChange={setGroup}
          items={[
            ["all", "All series"],
            ...Object.keys(libraries[library] || {}),
          ]}
        />
      </div>
      <div className="card-strip" ref={list}>
        {filtered.map((it) => (
          <PresetCard
            key={it.id}
            item={it}
            select={select}
            active={it.id === current}
            thumb={thumbs[it.id]}
          />
        ))}
      </div>
      {!full && (
        <div className="gallery-foot">
          <span>{filtered.length} presets</span>
          <div>
            {[-1, 1].map((d) => (
              <button
                key={d}
                aria-label={d < 0 ? "Previous presets" : "Next presets"}
                onClick={() =>
                  list.current?.scrollBy({
                    left: d * list.current.clientWidth * 0.8,
                    behavior: "smooth",
                  })
                }
              >
                {d < 0 ? <ChevronLeft size={15} /> : <ChevronRight size={15} />}
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
