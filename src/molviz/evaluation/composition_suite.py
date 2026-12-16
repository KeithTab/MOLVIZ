"""Rebuild independent v2 scenes from bundled inputs and reopen them without autoexec."""

import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from molviz.local_studio.planning.compose import compose, edit_design, layer_defaults
from molviz.reference.analysis import analyze, difference
from molviz.local_studio.composition.contract import material_graph
from molviz.local_studio.compiler import Recipe


# Perturb only the disposable in-memory scene. A no-op replay must fail verification.
PERTURB = """
import bpy
for obj in bpy.context.scene.objects:
    if obj.type == "LIGHT":
        obj.data.energy = 0
    if obj.get("role") == "molecular_layer":
        obj.data.vertices[0].co.x += 3
for mat in bpy.data.materials:
    if mat.get("molviz_graph"):
        mat.node_tree.nodes.clear()
"""


def cases(reference):
    draft = compose("Triangular sweep residues 6-24, ligand", reference=reference)
    layers = list(draft["design"]["layers"])
    for kind, selection in [
        ("ribbon", dict(start=44, end=56)),
        ("trace", dict(start=102, end=118)),
        ("atoms", dict(scope="site", radius=4.6)),
        ("distances", {}),
        ("envelope", {}),
    ]:
        layer = layer_defaults(kind, kind, "glass" if kind == "envelope" else "accent")
        layer["selection"].update(selection)
        layers.append(layer)
    # Together with the reference finish, exercise all nine supported operations.
    accent = material_graph("accent", "#E58737")
    accent["nodes"].extend([
        dict(id="texture", op="noise", scale=7, detail=3),
        dict(id="tint", op="ramp", low="#BE562B", high="#F5B244", factor="texture"),
        dict(id="glow", op="emission", color="tint", strength=.6),
        dict(id="edge", op="facing", blend=.35),
        dict(id="mix", op="mix_shader", a="finish", b="glow", factor="edge"),
    ])
    accent["output"] = "mix"
    draft = edit_design(draft, {
        "design.layers": layers,
        "design.materials": [*draft["design"]["materials"], accent,
                             material_graph("glass", "#A0C3DB", opacity=.15)],
    })
    yield "six_layers", "1MBO.pdb", draft
    yield "no_ligand", "1ORC.pdb", draft
    yield "mmcif", "1AKI.cif", compose("ribbon", reference=reference)
    yield "density", "myoglobin_model.mrc", compose(
        data=dict(source="map", id="myoglobin_model.mrc"), reference=reference)
    for key in ("bj_dna_v1", "biochemistry_section_v1"):
        base = Recipe.load(key)
        yield key, base["data"]["id"] + ".pdb", compose(base=base, reference=reference)


def check(name, folder, reference, draft):
    manifest = json.loads((folder / "scene.json").read_bytes())
    authored = Recipe.load(folder / "recipe.json")
    if authored["render"]["resolution"] != draft["render"]["resolution"]:
        raise ValueError("Preview lost the full-size output setting.")
    metrics = manifest["checks"]
    if not metrics["materials"]:
        raise ValueError("No compiled material bindings.")
    if name in ("six_layers", "no_ligand"):
        layers = metrics["layers"]
        guides = layers["distances"].get("distances_angstrom")
        if len(layers) != 6 or bool(guides) != (name == "six_layers"):
            raise ValueError("Distance guides do not match the ligand selection.")
        if name == "six_layers" and any(not m["vertices"] for m in layers.values()):
            raise ValueError("One or more layers has no geometry.")
        if name == "no_ligand" and (layers["distances"]["vertices"] or not layers["atoms"]["notes"]):
            raise ValueError("Missing ligand must skip guides and explain the fallback.")
    observed = analyze(folder / "preview.png")
    return dict(backend=manifest["backend"], materials=len(metrics["materials"]),
                layers=metrics["layers"], distance=difference(reference.profile, observed.profile))


def run_composition_suite(root, blender, out):
    reference = analyze(root / "evaluation/golden/figure_chains_v1.png")
    command = [blender, "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1"]
    results = []
    for name, filename, recipe in cases(reference):
        path = root / "resources/structures" / filename
        try:
            with TemporaryDirectory() as tmp:
                work = Path(tmp)
                recipe.save(work / "input.json")
                subprocess.run([
                    *command, "--python", str(root / "cli.py"), "--", "render",
                    "--recipe", str(work / "input.json"), "--pdb", str(path),
                    "--preview", "--out", tmp,
                ], check=True)
                # Test both the saved scene and the compiler's fresh, locally
                # generated program. Never execute a file from a user workspace.
                restore = ["--python-expr", PERTURB, "--python", str(work / "design.py")]
                for replay in ([], restore):
                    subprocess.run([
                        *command, str(work / "scene.blend"), *replay,
                        "--python", str(root / "evaluation/check_blend.py"), "--", "--verify", str(path),
                    ], check=True)
                results.append(dict(case=name, passed=True, **check(name, work, reference, recipe)))
        except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as error:
            results.append(dict(case=name, passed=False, error=str(error)))
    passed = all(row["passed"] for row in results)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dict(passed=passed, results=results), indent=2) + "\n")
    if not passed:
        raise ValueError(f"Composition regression failed. Inspect {out}")
    print(f"[MOLVIZ] Passed {len(results)} composition regressions. Report {out}")
