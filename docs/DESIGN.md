# Interfaces and module contracts

## Repository layout

    recipes/       JSON schema and verified presets
    assets/        CC0 coordinates and a generated MRC grid
    config.py      Recipe loading, validation and bound resolution
    data.py        Atom selection, contours and geometry mathematics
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
    packaging/     Linux runtime provisioning, dependency locks and release ZIP builder
    docs/          Design, workflow and tutorial evidence

## Pipeline

The host resolves a filename, PDB accession or EMDB accession. A cache miss invokes the system interpreter and acquire.py. Blender receives a local file, validated JSON and explicit overrides. The recipe is resolved into primitive parameters. data returns a Structure in centered ångströms; represent builds tagged Blender Objects, Meshes and materials; annotate resolves targets and can cut surface meshes; stage fits the camera to the final geometry. eval checks scale, identities, coverage and projection. render writes scene.blend, render.png, preview.png, scene.json and provenance.json. A preview-only run publishes the editable blend, 640 × 360 or smaller aspect-preserving image and both manifests. Publishing locks the output directory and rolls back ordinary filesystem errors. Each agent attempt keeps its own audit directory.

## Module design cards

| Card | Responsibility | Public interface | Data passed | Dependencies | Invalid inputs | Verification |
|---|---|---|---|---|---|---|
| C1 | Load and resolve the recipe | Recipe.load(path), save(path), validate(), resolved(value) | Versioned JSON and schema | Python stdlib | Missing/extra properties, unknown enums, bound violations, incompatible representations | Preset load, save/reload and intentionally invalid mutations |
| C2 | Read structure data and build numeric geometry | load_structure(path,spec), helix_runs(points,cutoff), catmull_rom(points,subdiv), sweep(points,profiles), load_map(path,spec) | Atom, Structure, chain fragments, bonds or density triangles, bounds and coordinate offset | stdlib; pinned mrcfile only on map input | Empty selection, malformed loops, duplicate serials, invalid map scale, invalid isovalue | 1MBO and 1AKI counts, bbox, Cα interpolation, normal winding, map axis permutations |
| C3 | Build supported molecular geometry and colors | build_structure(structure,recipe) | Tagged mesh objects, atom IDs, residue mapping, element materials | bpy, mathutils, data | Missing ligand, mesh validation failure | Molecular coverage and geometry compared with source |
| C4 | Bind annotations to selected data | apply_annotations(objects,structure,recipe) | Residue serial and name, ligand selection, ring or cut plane | bpy, bmesh, mathutils, represent, stage | Ambiguous/missing target, mismatched residue identity, unsupported plane | Leader anchor, label text, expected counts, residue identity, retained plane side and halo center |
| C5 | Fit a camera and light the visible geometry | build_stage(objects,recipe), view_rotation(camera) | World, lights, Camera, projection and object bounds | bpy, mathutils | Invalid nonzero direction or out-of-range framing | Entire projected mesh and font bounds inside frame and camera depth range |
| C6 | Configure and export | configure(recipe), export(out,recipe,path,structure,checks,preview) | Render settings, compositor NodeGroup, PNG and blend, build and data digests | bpy, stdlib | Incorrect Blender version, unavailable explicitly requested device, failed PNG creation | 1080p Cycles/EEVEE, successful reopen, deterministic pixels, active device in manifest |
| C7 | Dispatch host tools and compile inside Blender | main(argv), blender_bin(), source(value,embedded,kind) | Validated CLI arguments, local coordinate path and staged output | stdlib | Bad accession/path or unsupported command | Both CLI entry points, negative GPU probe, publication rollback |
| C8 | Evaluate source correspondence, tech and appearance | validate_scene(structure,recipe), run_suite(...), run_first_pass(...), score(review) | Source geometry, reopened scene, RGB pairs, image-keyed scorecards | Blender runtime and bundled NumPy, host stdlib and pytest | Missing objects, changed coordinates/scale, frame clipping, mismatched review key, SSIM below 0.98 | Three corruptions, per-preset regression, independent briefs, paired human scorecard import |
| C9 | Plan, critique and extract tutorial methods | list_recipes(), candidates(...), fill_recipe(...), run_agent(...), ModelClient.ask(...), extract(text), mine(...) | Validated parameter edits, PNG previews, weighted reviews, JSON event log and method record | Host stdlib and an optional configured multimodal service | Unavailable target, out-of-bounds edit, unknown operation, unregistered tutorial | 50 bilingual retrieval/preview cases, bounded best-round replay and mined/reopened real candidate |

## Runtime and CLI

Use Python 3.12.10 for orchestration. All 43 Linux Conda package builds are pinned by URL and hash in `packaging/locks/conda-linux-64.lock`. Project extras name the agent, eval and mining layers. JSON recipes and compile-time geometry logic use the standard library. Blender 5.3.0 embeds Python 3.13.13 and NumPy. The optional density reader is mrcfile 1.4.3 (BSD-3-Clause). blender-map.lock pins its wheel by SHA-256. The shipped SSIM evaluator uses Blender's bundled NumPy for the 7 × 7 RGB calculation. The agent uses the Python HTTP client for Chat Completions, Anthropic Messages and Gemini generateContent. Planner and critic transports can be configured separately. LocalModel remains an alias for existing integrations. These choices avoid requiring a cloud SDK, LPIPS, scikit-image or speech transcription for the implemented paths.

Host commands are render, eval, agent and mine. The embedded entry point accepts render after Blender's double dash. The host passes --python-exit-code 1. Fatal errors leave a nonzero status and a [MOLVIZ] diagnostic. README.md gives working commands. Each model round logs candidate/edits, actual preview file, scientific validation, critic response and export. A model can change only allowlisted schema parameters. The local rules path records the absence of a vision score.

## Future contracts

The current P2 acceptance lacks live inference on a user-selected local multimodal service and measured human adjustment times. The plan's P3 contract adds trajectories or explicitly registered states, assembly, binding/dissociation, cutaways and camera keys with per-frame validation. P4 adds method extraction from time-aligned video, MCP and weekly promotion of reviewed recipes. Density overlays, procedural membrane context, arbitrary arrow annotations and state transitions require additional builders and source-specific checks. They are tracked separately from completed standalone map contours, anchored callouts and static sections.
