# Changelog

## 0.13.0 · Style lab, native geometry and Studio Lite

This [Linux release](https://github.com/KeithTab/MOLVIZ/releases/tag/v0.13.0) brings the Style lab and workspace changes from the 0.12 series to the public builds. Start with a structure, compose a view and use an optional local reference image to design the materials and lighting. [Style lab walkthrough](docs/COMPOSITION.md)

- Choose Studio with Blender 5.3.0 included (463.2 MiB) or Studio Lite with an external Blender 5.3 installation (97.8 MiB). Both include the same desktop, offline structures, presets and MRC reader.
- Build the backbone, sweep custom sections, generate Gaussian envelopes and contour measured grids with one C++17 module shared by Studio and Blender. The interactive guide consumes packed arrays directly.
- Reuse cross-sections along a backbone and avoid duplicating native float32 density maps. The Python implementation remains available for portable installs and exported Blender programs.
- On WSLg, check for OpenGL 4.3 before opening a Blender scene or rendering with EEVEE. Studio can select Mesa software OpenGL for that process while leaving the 3D guide and Cycles CUDA settings intact.
- Check the selected backend with `--runtime-info` and the per-render `geometry_backend` field in `provenance.json`. [Timings, size and compatibility](docs/PERFORMANCE.md)

## 0.12.1 · Linux workspace refresh (local build)

- Navigate from the top bar. The molecular viewport, inspector and preset strip share a single window, with both render actions available at the bottom of the inspector.
- Enter **Focus mode** to check the camera framing. Use the floating controls or keyboard shortcuts to orbit, pan, zoom and restore the view.
- Search all 19 presets by title, ID, collection or series. Pick a landscape, square or portrait output size within the recipe's limits.
- Review the file name and pixel dimensions on **Figure**. Open artifacts and logs through **Run output**, or search **Run history** by job title, workflow or status.
- Reuse the current structure in **Brief planner** and **Method mining**. Style lab keeps the live guide and palette alongside the active editor.

[Desktop controls](docs/DESKTOP.md#compose-a-figure-in-3d)

## 0.12.0 · Style lab (local build)

- Create an independent recipe from coordinates or restyle a current scene. The 19 existing recipes still load as v1.
- Edit material graphs, optional molecular layers and lighting while retaining a hand-composed camera. A custom polygon can twist and taper along the selected backbone.
- Analyze a local reference and compare its appearance with a rendered result. Free composition can make up to three preview attempts and retain the best valid one.
- Save the full authored recipe with every v2 preview or figure. The matching Blender program replays the optional layer geometry, node trees and lights with auto-run disabled.
- Reopen a job using the original input digest or reuse its design on the current structure. The new composition regression checks six scenes and tests program replay after deliberately perturbing disposable copies.

[Style lab guide](docs/COMPOSITION.md) · [CLI](docs/CLI.md)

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

The Linux Tauri interface replaced the earlier Qt desktop. Host regression tests are grouped in `tests/`, and the Linux dependency locks are in `packaging/locks/`. Developers can build both the application wheel and AppImage with the project interpreter. [Build guide](docs/DESKTOP.md#verify-or-build)

### Verification

The desktop was tested on x86_64 Ubuntu 22.04 under WSL with external networking disabled and the source checkout, Conda and system Blender hidden. The packaged application rendered 1LMB from the interactive camera, completed planning, mining and evaluation, and rendered the bundled MRC grid from its CLI. Preview and full-resolution camera parameters agreed to an absolute tolerance of 1e-9. These renders used Cycles CPU. The host suite passed 42 tests and seven subtests.
