import { Button } from "@radix-ui/themes";
import {
  Box, Waypoints, FlaskConical, ListChecks, History, Settings, Upload, Square,
} from "lucide-react";
import logo from "../../packaging/appimage/org.molviz.studio.svg";

export const navigation = [
  ["render", "Render studio", Box],
  ["agent", "Brief planner", Waypoints],
  ["mine", "Method mining", FlaskConical],
  ["eval", "Evaluation", ListChecks],
  ["history", "Run history", History],
];

export default function Navigation({ page, setPage, open, active, cancel, ready }) {
  return (
    <header className="topbar">
      <div className="brand"><img src={logo} alt="" />MOLVIZ</div>
      <nav aria-label="Workspace">
        {navigation.map(([id, name, Icon]) => (
          <button
            key={id}
            title={name}
            aria-label={name}
            aria-current={page === id ? "page" : undefined}
            onClick={() => setPage(id)}
          >
            <Icon size={17} /><span>{name}</span>
          </button>
        ))}
      </nav>
      <div className="topright">
        {active ? (
          <button className="cancel-job" onClick={cancel} title="Cancel job">
            <Square size={13} /><span>Cancel job</span>
          </button>
        ) : ready && (
          <span className="runtime" title="Local engine"><i /><span>Local engine</span></span>
        )}
        <Button className="import-action" variant="outline" disabled={!ready}
          onClick={() => open("import")}>
          <Upload size={16} />Import structure
        </Button>
        <button className="icon-only" title="Workspace settings" aria-label="Workspace settings"
          disabled={!ready} onClick={() => open("settings")}>
          <Settings size={19} />
        </button>
      </div>
    </header>
  );
}
