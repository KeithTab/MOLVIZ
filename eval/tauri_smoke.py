"""Drive the production Linux webview and Blender with an isolated workspace."""

import argparse
import numpy as np
import json
import shutil
import subprocess
import threading
from pathlib import Path
from tempfile import mkdtemp

from molviz.cli import ROOT
from molviz.desktop import native, workbench


def exercise(out):
    from pytauri import Manager

    out.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(dir=out, prefix="studio-"))
    state, done = {}, threading.Event()
    original = workbench.Workbench

    class Isolated(original):
        catalog_reads = 0

        def model_catalog(self, role, provider, **kwargs):
            # Exercise discovery in the webview without consuming an account's credentials.
            if role == "planner" and provider == "compatible":
                self.catalog_reads += 1
                return [{"id": f"server-model-{self.catalog_reads}", "vision": None, "created": 1}]
            return [{"id": "server-vision", "vision": True}]

        def __init__(self):
            super().__init__(folder)
            self.settings.update(
                workspace=str(folder / "jobs"),
                blender="",
                models=workbench.EMPTY_MODELS,
            )

        def status(self, report=None):
            if report:
                state.update(report)
                if (
                    report.get("initial")
                    and shutil.which("import")
                    and shutil.which("xwininfo")
                ):
                    tree = subprocess.check_output(
                        ["xwininfo", "-root", "-tree"], text=True
                    )
                    match = next(
                        (
                            line.split()[0]
                            for line in tree.splitlines()
                            if '"MOLVIZ Studio"' in line
                        ),
                        None,
                    )
                    if match:
                        subprocess.run(
                            ["import", "-window", match, str(folder / "studio.png")],
                            timeout=12,
                            check=True,
                        )
                if report.get("done") or report.get("error"):
                    done.set()
            return super().status()

    workbench.Workbench = Isolated
    fixture = folder / "assignment.json"
    fixture.write_text(
        json.dumps(json.loads((ROOT / "eval/briefs.json").read_bytes())[:1])
    )
    script = (Path(__file__).with_name("tauri_smoke.js")).read_text(encoding="utf-8")
    args = dict(structure=str(ROOT / "assets/1LMB.pdb"), assignments=str(fixture))

    def setup(app):
        def drive():
            try:
                window = Manager.get_webview_window(app, "main")
                # Run the harness once the document has finished navigating.
                for _ in range(15):
                    window.eval(
                        "if(document.querySelector('.frame-box canvas') && !window.molvizTest) {"
                        "window.molvizTest=true; ("
                        + script
                        + ")("
                        + json.dumps(args)
                        + "); }"
                    )
                    if done.wait(1) or state.get("initial"):
                        break
                if not done.wait(180):
                    state["error"] = "Timed out waiting for the native webview."
            except Exception as error:
                state["error"] = str(error)
            finally:
                app.exit(0)

        threading.Thread(target=drive, daemon=True).start()

    try:
        native.launch(setup=setup)
    finally:
        workbench.Workbench = original
    (folder / "verification.json").write_text(json.dumps(state, indent=2))
    assert not state.get("error") and state.get("done"), state
    jobs = workbench.history(folder / "jobs")
    assert {
        j.record["workflow"] for j in jobs if j.record["status"] == "Completed"
    } == {"render", "mine", "eval", "agent"}
    renders = [
        j
        for j in jobs
        if j.record["workflow"] == "render" and j.record["status"] == "Completed"
    ]
    assert len(renders) == 2
    manifests = [json.loads(j.scene().read_bytes()) for j in renders]
    assert all(m["recipe"]["camera"].get("view") for m in manifests)
    for key in ("up", "distance", "target"):
        np.testing.assert_allclose(
            manifests[0]["recipe"]["camera"]["view"][key],
            manifests[1]["recipe"]["camera"]["view"][key],
            rtol=0,
            atol=1e-9,
        )
    assert any((j.outputs / "render.png").is_file() for j in renders)
    assert any(j.record["status"] == "Cancelled" for j in jobs)
    print("Tauri Studio verification passed.", folder, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "out/tauri")
    output = parser.parse_args().out.resolve()
    native.use_project_runtime([str(Path(__file__).resolve()), "--out", str(output)])
    exercise(output)
