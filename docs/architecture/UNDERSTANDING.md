# Understanding MOLVIZ

A project starts with coordinates or a density map and ends with an editable Blender scene. The desktop shows a 3D guide for framing and selection. Blender renders the final image. See [module contracts](DESIGN.md) for the code behind each step.

## Choosing a workflow

- **Local Studio** compiles a versioned recipe. Start from one of the 19 presets, build a new [Style lab composition](../guides/COMPOSITION.md), or use a brief and reference to propose parameters. The compiler checks the choices against the selected structure and records adjustments.
- **AI Studio** asks a configured planner to author Blender Python. The isolated build worker creates the scene and a separate Blender process renders it. A critic can review previews when explicitly enabled. The [AI Studio guide](../guides/AI_STUDIO.md) explains sharing controls, budgets, recovery and reuse.

Both paths use the input file, model number, chain and alternate location to identify the requested atoms. Transfer a camera from the guide to keep a particular viewpoint. For a reviewed composition, keep the exported scene and provenance alongside the PNG.

## Following the code

| Component under `src/molviz/` | Responsibility |
|---|---|
| `resources/presets/` and `local_studio/compiler/` | Define the JSON language, validate fields, resolve bounds and keep presets versioned. |
| `resources/structures/` and `structures/` | Keep CC0 coordinates or procedural assets, select a model/chain/conformer, center the backbone in ångströms, and prepare continuous sweeps. |
| `rendering/representations.py` | Convert measured coordinates to ribbon/cartoon, surface and atom representations. |
| `rendering/annotations.py` | Resolve labels, arrows, highlights and molecular context to source entities. |
| `rendering/camera.py` and `rendering/lighting.py` | Place area lights and a camera around visible geometry, with a controlled world background. |
| `rendering/renderer.py` | Pin the Blender API, seed, resolution, color transform, compositor and export settings. |
| `cli.py` | Assemble the same pipeline from host and Blender entry points. |
| `evaluation/` | Audit science, framing, assets, execution cost and image reproducibility. Keep aesthetic and human decisions separate from hard checks. |
| `local_studio/planning/` | Select recipes, request bounded changes, critique previews and record tool calls. |
| `ai_studio/` | Generate, validate and execute a model-authored Blender program in a separate worker. |
| `mining/` | Extract reusable methods from approved tutorials and submit recipe candidates for review. |

## What a recipe records

The [recipe schema](../../src/molviz/resources/schemas/recipe.json) defines supported fields. The compiler also checks relationships between fields, selected coordinates and the generated geometry.

| Section | Purpose |
|---|---|
| `id` and `meta` | Identity, version, tags and reproducible seed |
| `data` | Input format, accession or filename, model, chain and alternate location |
| `represent` and `annotate` | Molecular shapes, colors, selected ligands, labels and sections |
| `stage` and `camera` | Lighting, background, projection, field of view and framing |
| `render` | Engine, resolution, sample count, device and color transform |
| `design` | Optional v2 composition with typed shader graphs and source-bound layers |
| `constraints` | Allowed objects, scale, coverage and visibility checks |
| `provenance` | Method source and attribution |

## Reviewing the result

A preview is a small render of the scene. Review the selected chains, visible ligands and labels in Blender before publication. An artistic surface, generated membrane or model-authored shape may be illustrative. A successful render alone cannot establish a scientific claim.

The [verification guide](../guides/CLI.md#verification) covers repeatable scene and image checks. The [rubric](../../src/molviz/evaluation/RUBRIC.md) describes visual assessment.
