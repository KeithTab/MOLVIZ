"""Drive the production Linux webview and Blender with an isolated workspace."""

import argparse
import numpy as np
import json
import os
import shutil
import subprocess
import threading
from pathlib import Path
from tempfile import mkdtemp

from molviz.paths import EVALUATION, STRUCTURES
from molviz.desktop import native, workbench


def exercise(out, layout_only=False, study_only=False):
    if os.getenv("DISPLAY"):
        os.environ.setdefault("GDK_BACKEND", "x11")
    from pytauri import Manager, Size

    out.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(dir=out, prefix="studio-"))
    # Resolve Lite's external Blender before changing its XDG search path.
    os.environ.setdefault("MOLVIZ_BLENDER", workbench.blender_bin())
    # The live profile may be in either theme. Exercise the webview without
    # reading or changing the user's WebKit storage, theme or local cache.
    os.environ["XDG_DATA_HOME"] = str(folder / "web-data")
    os.environ["XDG_CACHE_HOME"] = str(folder / "web-cache")
    state, done, closed = {}, threading.Event(), threading.Event()
    window = None
    original = workbench.Workbench
    title = f"MOLVIZ Studio verification {os.getpid()}"

    class Isolated(original):
        catalog_reads = 0

        def model_catalog(self, role, provider, **kwargs):
            # Exercise discovery in the webview without consuming an account's credentials.
            if role == "planner" and provider == "compatible":
                self.catalog_reads += 1
                return [{"id": f"server-model-{self.catalog_reads}", "vision": None, "created": 1}]
            return [{"id": "server-vision", "vision": True,
                     "effort": {"supported_levels": ["low", "high", "max"], "default_level": "high"}}]

        def __init__(self):
            super().__init__(folder)
            self.settings.update(
                workspace=str(folder / "jobs"),
                blender="",
                models=workbench.EMPTY_MODELS,
            )

        def compose(self, **options):
            # Simulate a late guide request completing after Style lab opened.
            # The draft must use the editor's 1LMB selection even with 1MBO cached.
            if options.get("version"):
                self.ai_guide(str(STRUCTURES / "1MBO.pdb"), {}, [640, 360])
                state["draftInput"] = Path(options.get("input_path") or "").name == "1LMB.pdb"
            return super().compose(**options)

        def status(self, report=None):
            if report:
                state.update(report)
                if report.get("probeClose"):
                    window.close()
                if report.get("resize"):
                    window.set_size(Size.Logical(tuple(report["resize"])))
                snapshots = dict(
                    initial="studio", styleLab="style-lab", layers="layers", compare="compare",
                    ai="ai", night="night", compactAI="compact-ai", quick="quick",
                    batch="batch", rebuilt="restyle", chainChecks="chains", channels="channels", study="study", evidence="evidence", adjust="adjust", area="area",
                    effortSettings="effort-settings", effortControls="effort-controls",
                    focus="focus", browse="browse", planner="planner", settings="settings",
                    compact="compact", compactLab="compact-lab", medium="medium", error="failure",
                    author="author", result="figure", output="output", portrait="portrait",
                    help="tool-help", compactBrowse="compact-browse", laptop="laptop",
                    mining="mining", evaluation="evaluation", relinked="materials", history="history",
                )
                name = next((v for k, v in snapshots.items() if report.get(k)), None)
                if (
                    name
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
                            if f'"{title}"' in line
                        ),
                        None,
                    )
                    if match:
                        subprocess.run(
                            ["import", "-window", match, str(folder / f"{name}.png")],
                            timeout=12,
                            check=True,
                        )
                if report.get("done") or report.get("error"):
                    done.set()
            return super().status()

    workbench.Workbench = Isolated
    fixture = folder / "assignment.json"
    fixture.write_text(
        json.dumps(json.loads((EVALUATION / "briefs.json").read_bytes())[:1])
    )
    script = (Path(__file__).with_name("tauri_smoke.js")).read_text(encoding="utf-8")
    args = dict(layoutOnly=layout_only, studyOnly=study_only, structure=str(STRUCTURES / "1LMB.pdb"),
                companion=str(STRUCTURES / "1MBO.pdb"), assignments=str(fixture),
                reference=str(EVALUATION / "golden/figure_chains_v1.png"))

    def setup(app):
        def drive():
            nonlocal window
            try:
                window = Manager.get_webview_window(app, "main")
                window.set_title(title)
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
                if not done.wait(300):
                    state["error"] = "Timed out waiting for the native webview."
            except Exception as error:
                state["error"] = str(error)
            finally:
                if not state.get("error") and window:
                    try:
                        window.close()
                        if closed.wait(6):
                            return
                        state["error"] = "Closing the native window timed out."
                    except Exception as error:
                        state["error"] = str(error)
                app.exit(1)

        threading.Thread(target=drive, daemon=True).start()

    try:
        native.launch(setup=setup)
    finally:
        closed.set()
        workbench.Workbench = original
    (folder / "verification.json").write_text(json.dumps(state, indent=2))
    assert not state.get("error") and state.get("done"), state
    if layout_only:
        assert state["compact"] and state["focus"] and state["browse"], state
        print("Tauri layout verification passed.", folder, flush=True)
        return
    jobs = workbench.history(folder / "jobs")
    batch = [j for j in jobs if j.record.get("batch_id")]
    assert state["protectedClose"] and state["batchReopened"] and state["chainChecks"]
    assert sorted(j.record["status"] for j in batch) == ["Cancelled"] * 2 + ["Completed"] * 2
    completed = [json.loads((j.outputs / "session.json").read_bytes()) for j in batch if j.record["status"] == "Completed"]
    assert len({s["input"]["sha256"] for s in completed}) == 2
    assert all(s["calls"] == 0 and s["references"] and not s.get("final") for s in completed)
    jobs = [j for j in jobs if not j.record.get("batch_id")]
    studies = {j.record["operation"]: json.loads((j.outputs / "session.json").read_bytes())
               for j in jobs if j.record["workflow"] == "ai" and j.record["status"] == "Completed"}
    assert state["studyExport"] and {"quick", "adjust", "export"} <= studies.keys()
    assert not any(s["calls"] for s in studies.values())
    for s in [*completed, studies["quick"], studies["adjust"], studies["export"]]:
        assert s["settings"]["ink"] and s["versions"][0]["details"]["illustrated_edges"]
    assert studies["export"]["final"]["details"]["illustrated_edges"]
    assert not studies["restyle"]["versions"][0]["details"]["illustrated_edges"]
    assert state["rebuilt"] and studies["restyle"]["input"]["name"] == "1LMB.pdb"
    assert studies["restyle"]["settings"]["form"] == "surface" and not studies["restyle"].get("final")
    main, second = studies["quick"]["references"]
    assert main["region"] and not second["region"]
    assert main["profile"]["sha256"] == second["profile"]["sha256"] and "framing" not in second["roles"]
    assert studies["adjust"]["references"] == studies["quick"]["references"] == studies["export"]["references"]
    assert "lighting" not in studies["quick"]["references"][0]["roles"]
    view = studies["quick"]["settings"]["camera"]
    assert view and studies["adjust"]["settings"]["camera"] == view
    assert studies["export"]["final"]["details"]["camera_pose"] == view
    assert not studies["quick"].get("final") and not studies["adjust"].get("final")
    if study_only:
        print("Tauri study verification passed.", folder, flush=True)
        return
    assert {
        j.record["workflow"] for j in jobs if j.record["status"] == "Completed"
    } == {"render", "mine", "eval", "agent", "ai"}
    renders = [
        j
        for j in jobs
        if j.record["workflow"] == "render" and j.record["status"] == "Completed"
    ]
    assert len(renders) == 3 and state["aiMap"] and state["aiCamera"] and state["mcpMode"]
    assert state["effortSettings"] and state["effortControls"]
    assert state.get("draftInput"), state
    free = next(j for j in jobs if "--compose" in j.record.get("arguments", []))
    assert state.get("referencePlanner") and "--send-reference" not in free.record["arguments"]
    result = json.loads(next(free.outputs.glob("run-*/run.json")).read_bytes())
    assert result["mode"] == "composition" and result["score"] is None
    assert result["reference_distance"] is not None and result["backend"] == "local rules"
    manifests = [json.loads(j.scene().read_bytes()) for j in renders]
    design = next(m for m in manifests if m["recipe"]["meta"]["version"] == 2)
    assert state.get("composition") and design["recipe"]["design"]["key_angle"] == 24
    assert len(design["checks"]["layers"]) == 2 and design["checks"]["materials"]
    assert state.get("compare") and design["recipe"]["design"]["layers"][0]["twist"] == 125
    graphs = design["recipe"]["design"]["materials"]
    assert state.get("relinked") and any(
        n["id"] == "mix_2" and n["factor"] == "noise_1" for g in graphs for n in g["nodes"]
    )
    assert design["checks"]["layers"]["profile_1"]["vertices"] > 0
    assert "reference" in design["recipe"]["design"]
    assert all(m["recipe"]["camera"].get("view") for m in manifests)
    for key in ("up", "distance", "target"):
        for other in manifests[1:]:
            np.testing.assert_allclose(
                manifests[0]["recipe"]["camera"]["view"][key],
                other["recipe"]["camera"]["view"][key],
                rtol=0,
                atol=1e-9,
            )
    assert any((j.outputs / "render.png").is_file() for j in renders)
    assert any(j.record["status"] == "Cancelled" for j in jobs)
    print("Tauri Studio verification passed.", folder, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path.cwd() / "out/tauri")
    parser.add_argument("--layout-only", action="store_true", help="Check desktop layouts without rendering.")
    parser.add_argument("--study-only", action="store_true", help="Exercise the offline Blender study and edits.")
    args = parser.parse_args()
    output = args.out.resolve()
    runtime_args = ["-m", "molviz.evaluation.tauri_smoke", "--out", str(output)]
    native.use_project_runtime(runtime_args + (["--layout-only"] if args.layout_only else [])
                               + (["--study-only"] if args.study_only else []))
    exercise(output, args.layout_only, args.study_only)
