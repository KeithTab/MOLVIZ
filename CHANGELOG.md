# Changelog

## 1.5.0 · Molecular modeling in Quick

[Linux release](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.5.0) · [Quick guide](docs/guides/AI_STUDIO.md#read-the-geometry) · [Small molecules](docs/guides/USER_GUIDE.md#model-a-small-molecule) · [CLI](docs/guides/CLI.md#choose-the-input)

- Upgrade from 1.3.1 to one AI Studio workspace. The changes from the internal 1.4.0 build below are included in this release. See [migration notes](docs/guides/DESKTOP.md#moving-from-131) for previous projects.
- Reuse selected BioFig geometry directly in Studio. The app runs without a Skill installation, a model account or an extra chemistry environment.
- Follow the backbone with **Beaded trace** or open a **Cutaway** through a camera-facing envelope. Keep separate chains, sequence gaps and isolated anchors distinct. The original coordinates remain available in Blender.
- Read 3D MOL/SDF records. Display explicit hydrogens, color elements, draw supplied bond orders and preserve atom IDs and formal charges in the Blender source mesh. Support selected mmCIF component bond orders.
- Inspect nucleotide plates in 3D and in the render. Each plate uses complete rings in one residue. A supplied color reference overrides default element or base colors.
- Show relevant representations in Quick. Reopen saved selections, preserve a locked camera when switching representations, flag geometry extending outside the locked frame and use the same new forms from the CLI and MCP.

## 1.4.0 · One AI Studio workspace (local Linux build)

[First figure](docs/guides/USER_GUIDE.md) · [Migration](docs/guides/DESKTOP.md#moving-from-131) · [CLI](docs/guides/CLI.md) · [MCP](docs/guides/MCP.md)

- Open directly in AI Studio. Import a structure, choose Quick, Model or MCP, and review the result in one workspace. Find recent AI Studio jobs and starred versions from **Projects**.
- Remove Local Studio, Style lab, recipe presets, batch studies, the separate brief planner, method mining and standalone Evaluation. The CLI now exposes `studio`, `ai` and `mcp`. The legacy renderer and its catalog are outside the runtime and source distribution.
- Build the 3D guide directly from the selected coordinates or map. Preserve the camera for review and export. Show both protein and nucleic acid trace sites on mixed inputs.
- Retain the preview report, geometry checks, visual feedback when enabled and local approval. Quick omits configured provider credentials. Keep existing workspace files and skip non-AI jobs without rewriting them.
- Refresh both Linux AppImages, the Python wheel, the source kit and the illustrated manuals. Older notes below describe the indicated versions.

## 1.3.1 · Reference-guided scenes and local review

[Download Studio or Lite](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.3.1) · [First preview](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/AI_STUDIO.md#quick-study) · [MCP setup](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/MCP.md)

This Linux release includes the camera controls and MCP integration from the 1.2.1 and 1.3.0 development builds. Users of v1.2.0 can upgrade directly.

- [Quick](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/AI_STUDIO.md#quick-study) creates editable Blender Python, a preview and a scene from a structure and optional image. It runs locally without a model or the recipe compiler. Model and MCP remain available for custom instructions.
- Choose up to three samples, even from one image. Crop an area, select appearance channels or target a chain. Manual camera locks take precedence over suggestions. Full-subject and reference views can fit the evaluated mesh.
- Inspect a native-resolution detail, click a surface or background to recolor it, and review source proximity and occlusion. For tagged geometry, Studio checks each chain separately and rechecks missed points against the evaluated faces within a fixed budget. A local adjustment preserves the earlier version. Restyling uses the saved coordinates.
- Draw ribbons and strand arrows, nucleotide plates, explicit hetero bonds and optional transparent surface windows. Enable **Illustrated edges** for angle-dependent ink shading. Use deposited secondary records when available. Handle modified polymers, sparse traces, isolated atoms and density contours without requiring a ligand. Adapt fine surface relief to the shape sample and recognize pale subjects and separate background swatches.
- [Batch studies](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/AI_STUDIO.md#batch-studies) creates up to 64 independent local projects per queue. The CLI also accepts [role and region specifications](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/CLI.md#sample-a-reference).
- [MCP](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/MCP.md) now exposes 13 tools. An optional Codex launch connects only to the chosen project. Paged structure inspection preserves absolute chain indices. The preview report counts every chain and prioritizes incomplete matches. Local approval is bound to one version and its scene digest. An explicit handoff can start from a prior scene.
- Model review can progress through composition, appearance and detail, stop on repeated or declining results and include one opt-in detail crop. Preview approval, thumbnail sharing and preview sharing are separate controls.
- Added [cross-input validation](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/development/STUDIO_VALIDATION.md) with offline reference combinations, a separate comparison set, sparse-coordinate checks and desktop and MCP exercises. Both Linux editions were also checked on an RTX 3060 with CUDA.

## 1.3.0 · External agents through MCP (local Linux build)

- Choose **Internal agent** or **External agent** in AI Studio. The [Codex walkthrough](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/MCP.md) covers setup, scene creation, preview review and export. Both Linux AppImages include the stdio server.
- Hand off one structure with a private project ID and a snapshot of the selected view. Share reference thumbnails and rendered previews independently. Revoke access from Studio or the CLI and keep the local project.
- Let the connected client submit Blender Python, revise a saved scene, poll progress, cancel a task or export a selected version. Preview attempts and per-task time limits are independent of the client's model budget.
- Use `molviz mcp prepare`, `molviz mcp serve` and `molviz mcp revoke` without opening the desktop. Existing Local Studio and internal model workflows remain available.

## 1.2.1 · AI Studio camera control (local Linux build)

- Orbit, roll, pan, zoom, center or choose a view to lock the camera for the next AI Studio submission. Switch off **Lock 3D camera** to let the planner compose the scene. Adding a reference preserves the chosen setting.
- Blender checks the locked camera transform and projection and records the original orbit center in the preview and final scene reports. Reframe an existing version locally through **Version actions → Render selected version**.
- Bundled structures retain their identity when an AppImage mount changes an inode. External files retain the usual change checks.

## 1.2.0 · AI Studio, reusable designs and a reorganized Linux application

[Download Studio or Lite](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.2.0) · [Desktop guide](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/DESKTOP.md) · [AI Studio guide](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/AI_STUDIO.md)

This release brings the changes from the 0.13.1, 1.0 and 1.1 development builds to users upgrading from v0.13.0.

- Choose **Local Studio** to render a preset or a Style lab composition. Choose **AI Studio** for model-authored Blender programs with optional image review, version comparisons, local reuse and recovery.
- Set DeepSeek reasoning effort per role or per run. Request and time budgets, reference sharing and preview sharing remain separate controls.
- Download a versioned AppImage directly from the release. Local builds provide stable launchers at `dist/current/MOLVIZ-Studio.AppImage` and `dist/current/MOLVIZ-Studio-Lite.AppImage` and keep earlier builds under `dist/archive/`.
- The Python code now lives in `src/molviz/`. Local Studio keeps the recipe compiler and Style lab. AI Studio owns its project archive, generation, validation, execution and recovery. Shared model adapters, structure readers, references and geometry have dedicated packages.
- The 19 presets retain their IDs. Bundled examples and presets support previous CLI paths, and user files take precedence. Project histories, model settings and saved scene formats stay in place.
- Style lab now binds each draft to the editor’s input file, model, chain and alternate location. A late viewport update can no longer substitute its cached structure. Modified coordinate files prompt a fresh import.
- The native Tauri host and compiled web assets ship together in the Python package. Developers can build the Linux executables directly from the public checkout.
- The [documentation index](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/README.md) links operating guides, the architecture, developer checks and tutorials. The illustrated guides retain their original version labels.

## 1.1.0 · DeepSeek reasoning controls and Blender scene construction (local Linux build)

- Choose **Off**, **Low**, **High** or **Max** for DeepSeek in Model services. Save independent planner and image critic defaults, or override them for one AI Studio run. Existing Flash profiles retain their previous non-thinking behavior.
- Inspect the model, chosen level, request purpose and reported tokens in the project. The official thinking modes use a streamed response. Studio discards reasoning text and refuses to execute a partial answer. Network failures stop the request without an automatic retry.
- Build surfaces, atom groups and bonds with local mesh helpers. Scripts can fit a chosen camera direction, access solvent separately and use permitted BMesh operations. The original coordinate archive retains every selected atom.
- Identify repeated sphere creation in simple loops, report construction timeouts and remove specific stray closing tags before Python validation. Repairs share the existing time and call limits and stop on an identical failed response.
- Open **Code → Retry locally** or use `molviz ai --recover` to validate a failed first design again. The new job uses the archived input and selected text, keeps the original record and makes no model calls.
- The CLI accepts `--effort` for a DeepSeek planner and `--critic-effort` for a separately configured DeepSeek critic.

[AI Studio guide](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/AI_STUDIO.md#choose-reasoning-effort) · [Illustrated PDF](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/AI_STUDIO.pdf)

## 1.0.0 · Two studios and a project library (local Linux build)

- **AI Studio** opens a molecular input and a brief, with up to three optional references. The planner writes Blender Python for a new scene and can edit an existing version. Each project records previews, cumulative code, individual edits, model identities, call counts and available token usage.
- Set request, time and round limits. Opt in to sending reduced references or rendered previews separately. A visual critic can compare the previews and guide another pass. If a later review fails, Studio can still export the best completed version.
- Build generated geometry in an isolated Linux process. Reopen the scene for Cycles with automatic script execution disabled. A separate check verifies an explicitly requested GPU before contacting the model.
- Compare images with a slider, inspect rejected code, save a PNG, Blender file or script and revisit a prior version. Render a selected scene with a new camera or apply a saved program to another structure locally.
- **Local Studio** keeps the recipe compiler, 19 presets and Style lab. The **Tools** menu contains Brief planner, Method mining and Evaluation. **Library** collects jobs, favorite projects and saved scripts. Adjustable panels, a dark theme and the device display work across the workspace.
- The Linux AppImages include the isolation helper. The CLI adds `molviz ai`. Both Studio and Lite use Blender 5.3. The checkout and packaged builds share the same model and request controls.

[AI Studio guide](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/AI_STUDIO.md) · [Build and verify](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/DESKTOP.md#verify-or-build) · [Architecture](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/architecture/DESIGN.md#ai-studio)

## 0.13.1 · Model-assisted design reliability (local build)

- A reference image can be the entire brief. Studio supplies the JSON instructions required by DeepSeek and shows a specific diagnostic for common API failures.
- The planner and reviewer accept either an edit object or a list of path and value pairs. Free composition keeps the camera locked when a reviewer also suggests useful lighting edits.
- Model proposals can recover from disconnected material nodes, redundant mixes and incompatible surface colors. Style lab and job logs report these adjustments. Invalid visual fields can trigger one text-only correction request to the same planner.
- The renderer increases Gaussian grid spacing when a layer exceeds its mesh budget. The final recipe and Blender program use the grid that passed validation.

[Model setup](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/DESKTOP.md#files-and-model-settings) · [Automatic adjustments](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/COMPOSITION.md#automatic-adjustments)

## 0.13.0 · Style lab, native geometry and Studio Lite

This [Linux release](https://github.com/KeithTab/MOLVIZ/releases/tag/v0.13.0) brings the Style lab and workspace changes from the 0.12 series to the public builds. Start with a structure, compose a view and use an optional local reference image to design the materials and lighting. [Style lab walkthrough](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/COMPOSITION.md)

- Choose Studio with Blender 5.3.0 included (463.2 MiB) or Studio Lite with an external Blender 5.3 installation (97.8 MiB). Both include the same desktop, offline structures, presets and MRC reader.
- Build the backbone, sweep custom sections, generate Gaussian envelopes and contour measured grids with one C++17 module shared by Studio and Blender. The interactive guide consumes packed arrays directly.
- Reuse cross-sections along a backbone and avoid duplicating native float32 density maps. The Python implementation remains available for portable installs and exported Blender programs.
- On WSLg, check for OpenGL 4.3 before opening a Blender scene or rendering with EEVEE. Studio can select Mesa software OpenGL for that process while leaving the 3D guide and Cycles CUDA settings intact.
- Check the selected backend with `--runtime-info` and the per-render `geometry_backend` field in `provenance.json`. [Timings, size and compatibility](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/development/PERFORMANCE.md)

## 0.12.1 · Linux workspace refresh (local build)

- Navigate from the top bar. The molecular viewport, inspector and preset strip share a single window, with both render actions available at the bottom of the inspector.
- Enter **Focus mode** to check the camera framing. Use the floating controls or keyboard shortcuts to orbit, pan, zoom and restore the view.
- Search all 19 presets by title, ID, collection or series. Pick a landscape, square or portrait output size within the recipe's limits.
- Review the file name and pixel dimensions on **Figure**. Open artifacts and logs through **Run output**, or search **Run history** by job title, workflow or status.
- Reuse the current structure in **Brief planner** and **Method mining**. Style lab keeps the live guide and palette alongside the active editor.

[Desktop controls](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/DESKTOP.md#compose-a-figure-in-3d)

## 0.12.0 · Style lab (local build)

- Create an independent recipe from coordinates or restyle a current scene. The 19 existing recipes still load as v1.
- Edit material graphs, optional molecular layers and lighting while retaining a hand-composed camera. A custom polygon can twist and taper along the selected backbone.
- Analyze a local reference and compare its appearance with a rendered result. Free composition can make up to three preview attempts and retain the best valid one.
- Save the full authored recipe with every v2 preview or figure. The matching Blender program replays the optional layer geometry, node trees and lights with auto-run disabled.
- Reopen a job using the original input digest or reuse its design on the current structure. The new composition regression checks six scenes and tests program replay after deliberately perturbing disposable copies.

[Style lab guide](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/COMPOSITION.md) · [CLI](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/CLI.md)

## 0.11.0 · Live model discovery

- Model ID menus query the selected service and account on open and on refresh. Manual IDs and previously saved selections remain available.
- Each model role can follow the newest dated catalog entry at job start. The run records its resolved ID for reproducibility.
- The Linux AppImage includes the direct API key settings introduced in 0.10.2. [Linux release](https://github.com/KeithTab/MOLVIZ/releases/tag/v0.11.0)

## 0.10.2 · Desktop API keys (local build)

- Paste a provider API key directly into the planner or image critic settings. Each role can save, replace or remove its own key.
- Studio stores saved keys in the owner's private preferences and passes them to the agent on stdin. Workspace snapshots remain portable, and existing environment-based configurations continue to work.

## 0.10.1 · Model service pickers

- Choose a model ID or API base URL from a dropdown in **Brief planner → Model services**, or enter a custom value. The planner and image critic keep their own settings.
- Model suggestions follow the provider, the selected local server and the role's image-input needs. The menus work offline and support keyboard selection.
- Imported roles that omit a provider now display their OpenAI-compatible configuration correctly.

## 0.10.0 · Standalone Linux desktop

**MOLVIZ Studio ships as a single Linux x86_64 AppImage.** It includes CPython 3.12, the Tauri and WebKitGTK runtime, Blender 5.3.0, the MRC reader, and the bundled structures and presets. The desktop and embedded CLI run offline on bundled inputs. Systems without FUSE can extract and reuse the runtime automatically. [GitHub release](https://github.com/KeithTab/MOLVIZ/releases/tag/v0.10.0)

### Desktop and rendering

- Import PDB or mmCIF coordinates, orbit and pan in the 3D viewport, and use the displayed camera for a Blender preview or full-resolution figure.
- Choose among 19 presets in the Basic modeling, Luminous Lab and Brady Johnston libraries. Ligand-aware recipes adapt to the selected coordinates, including proteins without a ligand.
- Export an editable Blender scene, PNG images, the effective recipe, scientific checks and input provenance. The desktop also supports density maps, brief planning, method mining, job cancellation and run history.
- Configure the planner and vision critic independently. Local recipe selection is available out of the box.

### Changes from the development builds

The Linux Tauri interface replaced the earlier Qt desktop. Host regression tests are grouped in `tests/`, and the Linux dependency locks are in `packaging/locks/`. Developers can build both the application wheel and AppImage with the project interpreter. [Build guide](https://github.com/KeithTab/MOLVIZ/blob/v1.3.1/docs/guides/DESKTOP.md#verify-or-build)

### Verification

The desktop was tested on x86_64 Ubuntu 22.04 under WSL with external networking disabled and the source checkout, Conda and system Blender hidden. The packaged application rendered 1LMB from the interactive camera, completed planning, mining and evaluation, and rendered the bundled MRC grid from its CLI. Preview and full-resolution camera parameters agreed to an absolute tolerance of 1e-9. These renders used Cycles CPU. The host suite passed 42 tests and seven subtests.
