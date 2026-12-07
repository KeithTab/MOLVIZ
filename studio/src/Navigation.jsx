import {
  Orbit,
  Box,
  Waypoints,
  FlaskConical,
  ListChecks,
  History as HistoryIcon,
  Folder,
  Settings2,
} from "lucide-react";
export const navigation = [
  ["render", "Render studio", Box],
  ["agent", "Brief planner", Waypoints],
  ["mine", "Method mining", FlaskConical],
  ["eval", "Evaluation", ListChecks],
  ["history", "Run history", HistoryIcon],
];
export default function Sidebar({ page, setPage, settings, open }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-icon">
          <Orbit size={31} strokeWidth={1.6} />
        </div>
        <div>
          <b>MOLVIZ</b>
          <small>STUDIO</small>
        </div>
      </div>
      <div className="side-micro">WORKSPACE</div>
      <nav>
        {navigation.map(([id, name, Icon]) => (
          <button
            key={id}
            aria-label={name}
            aria-current={page === id ? "page" : undefined}
            className={page === id ? "active" : ""}
            onClick={() => setPage(id)}
          >
            <Icon size={18} />
            <span>{name}</span>
            {page === id && <i />}
          </button>
        ))}
      </nav>
      <div className="side-foot">
        <button onClick={open} title={settings?.workspace}>
          <Folder size={17} />
          <span>
            {settings?.workspace.split("/").filter(Boolean).at(-1) ||
              "Workspace"}
          </span>
        </button>
        <button onClick={open}>
          <Settings2 size={17} />
          <span>Settings</span>
        </button>
        <div className="engine-status">
          <i />
          Local workspace
        </div>
      </div>
    </aside>
  );
}
