# Interfaces and module contracts

## Repository layout

The installable package is [src/molviz](../../src/molviz). The host, embedded Blender scripts and packaged applications import the same modules. All paths in the Python table are relative to this package.

| Area | Responsibilities |
|---|---|
| `cli.py`, `__main__.py`, `paths.py` | Command dispatch, package resources, checkout tools and compatibility with older example paths |
| `structures/` | Resolve local files and accessions, parse PDB and mmCIF, select atoms and models, load MRC and CCP4 volumes |
| `geometry/` | Shared numerical operations, Python reference implementation and optional stable-ABI C++17 kernels in `cpp/` |
| `rendering/` | Blender discovery, Cycles devices, cameras, lighting, materials, molecular representations, annotations and export |
| `local_studio/compiler/` | Preset lookup, recipe validation, adaptation to available molecular features and ordered scene compilation |
| `local_studio/composition/` | Recipe v2 layers, typed shader graphs, validation and export of the replay program |
| `local_studio/planning/` | Recipe retrieval, local drafting, model-assisted planning and iterative scoring |
| `ai_studio/` | Independent program generation, validation, isolated scene builds, local recovery and project archives |
| `external_agent/` | Local project grants, MCP over stdio, render supervision and isolated AI Studio preview and export jobs |
| `models/` | Provider configuration, model discovery, effort choices, transport, streaming and protocol adapters in `providers/` |
| `reference/` | Analyze local images, produce reduced references and compare appearance |
| `desktop/` | Tauri configuration, native commands, workbench, job controls, saved settings and the compiled `web/` bundle |
| `evaluation/`, `mining/` | Scene validation, offline fixtures, benchmarks, desktop verification and method extraction |
| `resources/` | Example structures, preset catalog and libraries, recipe schema and examples for model settings and method mining |

The Tauri host loads the [compiled web interface](../../src/molviz/desktop/web) from the application package. The React shell groups the 3D viewport, studio panels, settings and project library by feature. The public checkout supplies JavaScript, CSS, bundled fonts and notices for the interface. Packaging reuses those assets without a Node.js build.

The repository root keeps Python metadata and launchers alongside `src/`, `packaging/`, `research/` and `docs/`. The short root `cli.py` still accepts older Python and direct Blender commands. Research scripts remain separate from runtime dependencies.

### Resource and release rules

- `resources/presets/catalog.json` maps stable IDs into `basic/` (9), `luminous_lab/` (6) and `brady_johnston/` (4). A supplied file takes precedence. The resolver accepts older `recipes/hero_v1.json` and `assets/1MBO.pdb` spellings when those files are absent.
- Bundled examples are read-only inputs. Downloads use the user's cache. Saved projects, credentials, favorites, model settings and histories keep their existing locations and formats.
- `packaging/build_appimage.py` builds the wheel and requested Linux executables. `packaging/build_bundle.py` exports the source archive. Both share `packaging/releases.py`. Each build goes into `dist/archive/v<version>/`. `dist/current` is a relative link. Adding a source archive for a future version leaves an active desktop build selected.
- The host uses CPython 3.12. Embedded Blender uses its own interpreter and NumPy. Blender loads the shared MOLVIZ code after its native search paths. The desktop and Blender can both use the same stable-ABI geometry extension.


## Pipeline

The desktop has two scene authors. Local Studio runs the recipe compiler. AI Studio runs a local or agent-authored Blender Python program in a separate process. They share input parsing, the coordinate frame, Cycles device selection and local job storage.

### Local Studio

The host resolves a filename, PDB accession or EMDB accession. A cache miss invokes the host interpreter and `structures/acquisition.py`. Blender receives a local file, validated JSON and explicit overrides. The recipe resolves to primitive parameters. `structures` returns a `Structure` in centered ångströms. `rendering/representations.py` builds tagged objects, meshes and materials. `rendering/annotations.py` resolves targets and can cut surface meshes. For v2, `local_studio/composition/build.py` generates selected molecular layers and assigns typed shaders before `rendering/camera.py` fits the camera. The validators check scale, identities, coverage, projection, layer geometry and material connections.

The exporter writes `scene.blend`, `render.png`, `preview.png`, `scene.json` and `provenance.json`. A preview-only run publishes an image up to 640 × 360 with the same aspect ratio. V2 adds the authored `recipe.json` and a matching `design.py`. Publishing locks the directory, checks for user edits to the two new files and rolls back ordinary filesystem failures. Each agent attempt keeps its own audit directory.

### AI Studio

`ai_studio/launch.py` handles `molviz ai` and desktop requests. The launcher imports the host source resolver and Blender selector without importing the recipe compiler. `desktop/projects.py` builds a neutral coordinate or contour guide and validates desktop actions. The AI Studio panel serializes the input selection, camera, resource limits and image permissions. Recipe style fields stay outside the AI request. Both the guide and the optional Blender function `frame_broadside()` use `ai_studio/execution/framing.py` to fit the source points to a principal-axis view. This calculation stays local. The AI reference analyzer also measures small saturated regions separately from the dominant palette.

Manual viewport edits enable the camera lock for the current guide. Resize and reference events do not change the lock. The desktop submits the direction, lens and view (target, distance and up vector) only when locked. The planner and critic receive the lock flag. Blender reconstructs a horizontal 36 mm perspective camera at the requested focal length and restores it after each script edit. The worker checks the transform and lens before saving and rendering, and checks again after rendering. A locked scene report preserves the original orbit pivot because the camera matrix alone cannot determine it.

1. **Prepare the project.** `ai_studio/projects/project.py` creates a private output directory and records an atomic `session.json`. `ai_studio/projects/inputs.py` snapshots atom positions, backbone segments, deposited bonds or the contour mesh in `.coordinates.json`. An existing project provides a version with its original input, code, scene and file hashes.
2. **Choose an author.** `ai_studio/generation/quick.py` generates a local program with no model clients. For a model-authored design, `generation/session.py` checks the isolated worker before requesting an edit. The call budget counts catalog pages, fallback, generation, repairs and critique. MCP uses the same build and render operations under a separate local grant.
3. **Construct the scene.** `ai_studio/validation/policy.py` checks syntax, imports and disallowed operations. `ai_studio/execution/runner.py` launches a Bubblewrap process with no external network, private temporary paths, read-only inputs and a writable results directory. The build process runs `ai_studio/execution/bridge.py` with no GPU devices or model credentials. It checks the archived source, scene and file references. The execution boundary is Linux process isolation. The Python checks provide earlier diagnostics.
4. **Render and review.** A fresh Blender worker reopens the scene with automatic script execution disabled. The host enforces the output dimensions, sample budget, camera lock and compute policy. The worker checks visible geometry and optionally samples its proximity to the source. The host checks regular files, Blender headers and nonblank PNG output. These checks do not establish that a model's scientific interpretation is correct.
5. **Choose and export.** An optional critic reviews a preview. The next program can edit that version or request a clean rebuild. A run keeps the highest-rated completed preview and renders it at the requested resolution. The chosen version, final output hashes, available usage data and each accepted program stay in the project. A failed review leaves completed versions usable.
6. **Continue locally.** A new job can re-render the selected scene, including an updated camera, or replay its cumulative program on new coordinates. Both paths skip model setup. A model-guided refinement starts a new job from the selected version. The Library stores stars separately from project data.

### Reference analysis and inspection

`reference/analysis.py` applies EXIF orientation, rounds normalized crop boundaries inward and measures a thumbnail. A region is a pixel boundary. `reference/transfer.py` applies a separate whitelist of appearance roles to the resulting measurements. A shared thumbnail still contains the visible pixels in that region. `reference/silhouette.py` uses alpha, a background estimate or a conservative focus cue. A flat swatch has no reliable silhouette. Quick merges attributes within their scene or chain scope.

The structure loader identifies modified polymer records and secondary ranges before constructing traces. `execution/views.py` derives whole-subject and optional detail poses from the visible points. `execution/framing.py` can refine the fit using evaluated mesh vertices. The neutral desktop guide and isolated worker share the pose calculations. A changed reference refreshes the list of available views without rewriting the earlier coordinate archive.

`execution/ribbons.py`, `bases.py`, `primitives.py` and `look.py` build and tag scene parts. `cutaway.py` wraps materials with a ray-dependent mask. `picking.py` follows the built-in windows for visible material selection. `audit.py` checks source support, trace alignment and geometric occlusion. `proximity.py` groups tagged meshes by chain and rechecks missed sites on evaluated faces within a fixed query and triangle budget. Shared meshes retain the global estimate. The report counts all chains and retains at most 64 detail rows with the lowest fractions of nearby sites. Indices follow the archived polymer order. The local interface resolves the names. MCP structure queries use the same indices across pages. `generation/quality.py` reports available evidence and per-reference deltas. A delta is omitted when the cue cannot be measured or the camera lock excludes it.

`reference/silhouette.py` estimates a foreground from transparency, border colors, low-contrast areas or local sharpness. A flat swatch can supply a separate canvas. `reference/transfer.py` applies the selected channels. Only a solid subject in a shape sample adjusts surface relief. The Gaussian width and threshold change together to keep the theoretical isolated-atom radius fixed. Adaptive backbone spacing and coarse grid limits take priority. The [validation report](../development/STUDIO_VALIDATION.md) describes the trade-offs.

`projects/review.py` reopens the verified scene in a separate worker to pick a material or render a native crop. A color adjustment writes a new project. Rebuilding from coordinates keeps the archived input and uses new appearance samples. `desktop/studies.py` runs a local queue of independent Quick requests, pins each source before dispatch and exposes ordinary Library records. [AI Studio controls](../guides/AI_STUDIO.md) · [Cross-input checks](../development/STUDIO_VALIDATION.md).

### External agents

The desktop and `molviz mcp prepare` call `external_agent/projects.py` to snapshot local inputs into a private job directory with a random 128-bit ID. A handoff carries its own camera, image permissions, attempt count and time limit. A handoff based on an earlier version copies the selected coordinates. The agent starts a new design and receives no earlier program or image by default.

`external_agent/server.py` exposes [13 MCP tools](../guides/MCP.md#tool-sequence) over stdio. The server accepts only external jobs in its configured workspace. It has no discovery tool for Library jobs. The client chooses the model and writes the code. The internal planner, critic and their credentials stay out of the external execution path.

`tasks.py` locks each project directory and passes the lock to a worker subprocess. The connection can launch one task at a time. Polling reads the shared job and session records. The worker validates scripts, reopens a verified base scene for incremental edits and stages previews before publication. It reuses the AI Studio isolation, camera and Cycles pipeline. Final export renders the selected saved scene and records `external-mcp` in provenance. A local revocation disables future calls while preserving the files.

Preview sharing gates image retrieval, native detail requests and pixel-derived comparisons. Local approval binds the version and its scene digest, checked in both the task controller and worker. `external_agent/codex.py` can launch an ephemeral CLI client in a temporary directory with one project-scoped server. Both the launcher and copied handoff use the same instructions. The client controls its own model usage.

### Reasoning and recovery

The saved model settings are role-specific. `desktop/projects.py` applies a one-run override to a copy of each active role. The frontend never needs the saved key. The DeepSeek adapter translates the selected level into Chat Completions parameters. The official thinking modes use `models/streaming.py` to process server-sent events, forward activity without text, discard reasoning and require a completed answer. The service name, model, selected effort and reported usage appear in the run record. A connection failure stops generation. A complete script that fails preflight can use another allowed request for a correction.

`ai_studio/recovery/compatibility.py` validates the original script, recognizes a narrow repeated UV-sphere pattern and validates the revision. `ai_studio/execution/primitives.py` builds grouped atom and bond meshes and can invoke the local Gaussian envelope kernel. Only the necessary geometry files are mounted into the builder. Water is kept separately from the default selection. The hidden coordinate mesh retains the full selection. The construction budget scales from 120 to 300 CPU seconds and is also subject to the job clock.

For a failed initial design, `--recover` uses a selected rejection and its parent coordinate snapshot. The host checks the displayed file digest and the archived coordinate hash, rejects modified or truncated scripts and runs the current validation, isolation, render and integrity checks. Older records without an original rejection digest can verify only the text selected now. Recovery saves a separate project with its parent and zero model calls. It does not load the original provider configuration.

## Shared numerical geometry

`geometry/backend.py` selects the portable Python implementation or the compiled `_mesh.abi3.so` extension. Studio and Blender run in separate processes. They load the same stable-ABI extension and share the same recipe, coordinate and material rules. The extension accepts contiguous numeric buffers, releases the interpreter lock during computation and returns Python-owned buffers. The desktop reads packed vertices and quads directly through NumPy.

`geometry/reference.py` supplies portable computations to the Python fallback and the exported Blender design program. The program includes the functions it needs and remains runnable in the matching scene without the extension. `geometry/projects.py` holds the Johnston study geometry. `local_studio/composition/geometry.py` interprets recipe selections and layers. [Numerical checks and timing](../development/PERFORMANCE.md)

## Recipe v2 and the compiler boundary

The versioned [schema](../../src/molviz/resources/schemas/recipe.json) retains the v1 shape. An upgrade adds an empty `design` object with no bindings, leaving the original node trees intact. Independent composition constructs a new draft from the selected data. The catalog stays separate. `agent.reference` decodes bounded still images with Pillow on the host. `agent.style` converts a measured palette and tone profile into editable material and stage values. `agent.compose` accepts a short local vocabulary or an allowlisted set of model edits.

The compiler exposes typed color, factor and shader sockets. A topological traversal checks every edge, detects cycles and rejects disconnected nodes. Selection operates on normalized input atoms. Extra meshes retain their source serials and only the points needed to rebuild them. The validator reconstructs them from the input and compares their vertices, faces, anchors and shader sockets. A sparse Gaussian grid and a deposited MRC grid share the same contour triangulator.

The Blender program exporter uses trusted Python definitions and literal values. The matching scene retains the original selections. Replaying the program can rebuild their geometry, lights and bound shaders in memory without the host package. Auto-run stays disabled. Neither planner nor critic supplies Python. [Format and operational limits](../guides/COMPOSITION.md)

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
| C9 | Plan, critique and extract tutorial methods | list_recipes(), candidates(...), fill_recipe(...), run_agent(...), ModelClient.ask(...), extract(text), mine(...) | Validated parameter edits, PNG previews, weighted reviews, JSON event log and method record | Host stdlib and an optional configured multimodal service | Unavailable target, out-of-bounds edit, unknown operation, unregistered tutorial | 58 bilingual retrieval/preview cases, bounded best-round replay and mined/reopened real candidate |
| C10 | Generate designs and compare references | compose(...), analyze(...), difference(...), refine(...) | Measured appearance, selections and v2 edits | Host stdlib, Pillow, optional planner and critic | Oversized images, stale digest, unknown edits | Local preview loop, privacy fixtures and native desktop comparison |
| C11 | Compile and replay v2 designs | graph_order(...), layer_meshes(...), build_design(...), export_program(...) | Typed nodes, anchor points, geometry, scene and sidecar digests | Standard library and Blender built-ins | Invalid links, sections, budgets or changed anchors | Six scene regressions with reopen, perturbation and replay |

## Runtime and CLI

Use Python 3.12.10 for orchestration. All 43 Linux Conda package builds are pinned by URL and hash in `packaging/locks/conda-linux-64.lock`. Project extras cover `agent`, `ai`, `desktop`, `eval` and `mining`. JSON validation and the portable curve and envelope implementations use the standard library. The two Linux AppImages include the optional C++ geometry extension. Blender 5.3.0 embeds Python 3.13.13 and NumPy. The optional density reader is mrcfile 1.4.3 (BSD-3-Clause). blender-map.lock pins its wheel by SHA-256. The shipped SSIM evaluator uses Blender's bundled NumPy for the 7 × 7 RGB calculation. The agent uses the Python HTTP client for Chat Completions, Anthropic Messages and Gemini generateContent. Planner and critic transports can be configured separately. LocalModel remains an alias for existing integrations. These choices avoid requiring a cloud SDK, LPIPS, scikit-image or speech transcription for the implemented paths.

Host commands are `render`, `compose`, `ai`, `batch`, `mcp`, `eval`, `agent`, `mine` and `studio`. The embedded entry point accepts render after Blender's double dash. The host passes --python-exit-code 1. Fatal errors leave a nonzero status and a [MOLVIZ] diagnostic. README.md gives working commands. In the recipe planner, each round logs candidates, edits, the preview file, scientific validation, critic response and export. Recipe edits are limited to allowlisted parameters. The local rules path records the absence of a vision score.
