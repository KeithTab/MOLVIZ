# Interfaces and module contracts

## Repository layout

    recipes/       JSON schema and verified presets
    assets/        CC0 coordinates and a generated MRC grid
    config.py      Recipe loading, validation and bound resolution
    data.py        Atom selection, coordinate parsing and MRC header validation
    geometry/      Shared paths, surfaces, project geometry and execution backend
    geometry/cpp/  C++17 primitives and the CPython stable-ABI bridge
    composition/   Recipe v2, shader graphs, selected layers and Blender program export
    represent.py   Materials and acknowledged molecular representations
    annotate.py    Ligand highlights, rings, sections and residue labels
    stage.py       Camera fitting and lighting
    render.py      Blender configuration, compositor and artifact export
    cli.py         Host launcher and embedded scene assembly
    acquire.py     Standalone host process for public archive downloads
    eval/          Runtime validation, benchmarks, assigned briefs and golden images
    tests/         Host-side compiler, provider and desktop regression tests
    agent/         Local planner, vision transport and bounded loop
    mining/        Local tutorial text to a reviewable candidate
    desktop/       Tauri host, native job services and bundled web assets
    studio/        React, Radix Themes and Three.js source and frontend build
    research/      Per-author tutorial reproductions and source inventories
    packaging/     Native build, dependency locks, Linux runtime and release builders
    docs/          Design, workflow and tutorial evidence

## Pipeline

The host resolves a filename, PDB accession or EMDB accession. A cache miss invokes the host interpreter and `acquire.py`. Blender receives a local file, validated JSON and explicit overrides. The recipe resolves to primitive parameters. `data` returns a Structure in centered ångströms. `represent` builds tagged objects, meshes and materials. `annotate` resolves targets and can cut surface meshes. For v2, `composition.build` generates selected molecular layers and assigns typed shaders before `stage` fits the camera. The validators check scale, identities, coverage, projection, layer geometry and material connections.

The exporter writes `scene.blend`, `render.png`, `preview.png`, `scene.json` and `provenance.json`. A preview-only run publishes an image up to 640 × 360 with the same aspect ratio. V2 adds the authored `recipe.json` and a matching `design.py`. Publishing locks the directory, checks for user edits to the two new files and rolls back ordinary filesystem failures. Each agent attempt keeps its own audit directory.

## Shared numerical geometry

`geometry/backend.py` selects the portable Python implementation or the compiled `_mesh.abi3.so` extension. Studio and Blender run in separate processes. They load the same stable-ABI extension and share the same recipe, coordinate and material rules. The extension accepts contiguous numeric buffers, releases the interpreter lock during computation and returns Python-owned buffers. The desktop reads packed vertices and quads directly through NumPy.

`geometry/reference.py` supplies portable computations to the Python fallback and the exported Blender design program. The program includes the functions it needs and remains runnable in the matching scene without the extension. `geometry/projects.py` holds the Johnston study geometry. `composition/geometry.py` interprets recipe selections and layers. [Numerical checks and timing](PERFORMANCE.md)

## Recipe v2 and the compiler boundary

The versioned [schema](../recipes/schema.json) retains the v1 shape. An upgrade adds an empty `design` object with no bindings, leaving the original node trees intact. Independent composition constructs a new draft from the selected data. The catalog stays separate. `agent.reference` decodes bounded still images with Pillow on the host. `agent.style` converts a measured palette and tone profile into editable material and stage values. `agent.compose` accepts a short local vocabulary or an allowlisted set of model edits.

The compiler exposes typed color, factor and shader sockets. A topological traversal checks every edge, detects cycles and rejects disconnected nodes. Selection operates on normalized input atoms. Extra meshes retain their source serials and only the points needed to rebuild them. The validator reconstructs them from the input and compares their vertices, faces, anchors and shader sockets. A sparse Gaussian grid and a deposited MRC grid share the same contour triangulator.

The Blender program exporter uses trusted Python definitions and literal values. The matching scene retains the original selections. Replaying the program can rebuild their geometry, lights and bound shaders in memory without the host package. Auto-run stays disabled. Neither planner nor critic supplies Python. [Format and operational limits](COMPOSITION.md)

## Module design cards

| Card | Responsibility | Public interface | Data passed | Dependencies | Invalid inputs | Verification |
|---|---|---|---|---|---|---|
| C1 | Load and resolve the recipe | Recipe.load(path), save(path), validate(), resolved(value) | Versioned JSON and schema | Python stdlib | Missing/extra properties, unknown enums, bound violations, incompatible representations | Preset load, save/reload and intentionally invalid mutations |
| C2 | Read structure data and build numeric geometry | load_structure(path,spec), helix_runs(points,cutoff), catmull_rom(points,subdiv), sweep(points,profiles), load_map(path,spec) | Atom, Structure, chain fragments, bonds or density triangles, bounds and coordinate offset | Standard library, optional C++17 module, NumPy and pinned mrcfile for maps | Empty selection, malformed loops, duplicate serials, invalid map scale, invalid isovalue | 1MBO and 1AKI counts, bbox, Cα interpolation, normal winding, map axis permutations |
| C3 | Build supported molecular geometry and colors | build_structure(structure,recipe) | Tagged mesh objects, atom IDs, residue mapping, element materials | bpy, mathutils, data | Missing ligand, mesh validation failure | Molecular coverage and geometry compared with source |
| C4 | Bind annotations to selected data | apply_annotations(objects,structure,recipe) | Residue serial and name, ligand selection, ring or cut plane | bpy, bmesh, mathutils, represent, stage | Ambiguous/missing target, mismatched residue identity, unsupported plane | Leader anchor, label text, expected counts, residue identity, retained plane side and halo center |
| C5 | Fit a camera and light the visible geometry | build_stage(objects,recipe), view_rotation(camera) | World, lights, Camera, projection and object bounds | bpy, mathutils | Invalid nonzero direction or out-of-range framing | Entire projected mesh and font bounds inside frame and camera depth range |
| C6 | Configure and export | configure(recipe), export(out,recipe,path,structure,checks,preview) | Render settings, compositor NodeGroup, PNG and blend, build and data digests | bpy, stdlib | Incorrect Blender version, unavailable explicitly requested device, failed PNG creation | 1080p Cycles/EEVEE, successful reopen, image comparison, render device in scene.json and geometry backend in provenance.json |
| C7 | Dispatch host tools and compile inside Blender | main(argv), blender_bin(), source(value,embedded,kind) | Validated CLI arguments, local coordinate path and staged output | stdlib | Bad accession/path or unsupported command | Both CLI entry points, negative GPU probe, publication rollback |
| C8 | Evaluate source correspondence, tech and appearance | validate_scene(structure,recipe), run_suite(...), run_first_pass(...), score(review) | Source geometry, reopened scene, RGB pairs, image-keyed scorecards | Blender runtime and bundled NumPy, host stdlib and pytest | Missing objects, changed coordinates/scale, frame clipping, mismatched review key, SSIM below 0.98 | Three corruptions, per-preset regression, independent briefs, paired human scorecard import |
| C9 | Plan, critique and extract tutorial methods | list_recipes(), candidates(...), fill_recipe(...), run_agent(...), ModelClient.ask(...), extract(text), mine(...) | Validated parameter edits, PNG previews, weighted reviews, JSON event log and method record | Host stdlib and an optional configured multimodal service | Unavailable target, out-of-bounds edit, unknown operation, unregistered tutorial | 50 bilingual retrieval/preview cases, bounded best-round replay and mined/reopened real candidate |
| C10 | Generate designs and compare references | compose(...), analyze(...), difference(...), refine(...) | Measured appearance, selections and v2 edits | Host stdlib, Pillow, optional planner and critic | Oversized images, stale digest, unknown edits | Local preview loop, privacy fixtures and native desktop comparison |
| C11 | Compile and replay v2 designs | graph_order(...), layer_meshes(...), build_design(...), export_program(...) | Typed nodes, anchor points, geometry, scene and sidecar digests | Standard library and Blender built-ins | Invalid links, sections, budgets or changed anchors | Six scene regressions with reopen, perturbation and replay |

## Runtime and CLI

Use Python 3.12.10 for orchestration. All 43 Linux Conda package builds are pinned by URL and hash in `packaging/locks/conda-linux-64.lock`. Project extras name the agent, eval and mining layers. JSON validation and the portable curve and envelope implementations use the standard library. The two Linux AppImages include the optional C++ geometry extension. Blender 5.3.0 embeds Python 3.13.13 and NumPy. The optional density reader is mrcfile 1.4.3 (BSD-3-Clause). blender-map.lock pins its wheel by SHA-256. The shipped SSIM evaluator uses Blender's bundled NumPy for the 7 × 7 RGB calculation. The agent uses the Python HTTP client for Chat Completions, Anthropic Messages and Gemini generateContent. Planner and critic transports can be configured separately. LocalModel remains an alias for existing integrations. These choices avoid requiring a cloud SDK, LPIPS, scikit-image or speech transcription for the implemented paths.

Host commands are `render`, `compose`, `eval`, `agent`, `mine` and `studio`. The embedded entry point accepts render after Blender's double dash. The host passes --python-exit-code 1. Fatal errors leave a nonzero status and a [MOLVIZ] diagnostic. README.md gives working commands. Each model round logs candidate/edits, actual preview file, scientific validation, critic response and export. A model can change only allowlisted schema parameters. The local rules path records the absence of a vision score.

## Future contracts

The current P2 acceptance lacks live inference on a user-selected local multimodal service and measured human adjustment times. The plan's P3 contract adds trajectories or explicitly registered states, assembly, binding/dissociation, cutaways and camera keys with per-frame validation. P4 adds method extraction from time-aligned video, MCP and weekly promotion of reviewed recipes. Density overlays, procedural membrane context, arbitrary arrow annotations and state transitions require additional builders and source-specific checks. They are tracked separately from completed standalone map contours, anchored callouts and static sections.
