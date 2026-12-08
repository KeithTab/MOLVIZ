# Changelog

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
