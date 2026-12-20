# AI Studio architecture

MOLVIZ 1.5.0 has one authoring workflow. Quick, a configured model and an external MCP client supply Blender Python through different paths. They share the same project snapshot, program checks, Blender workers, saved versions and export logic.

## Repository layout

| Responsibility | Code |
| --- | --- |
| Entry points | `src/molviz/__main__.py` and `cli.py` dispatch `studio`, `ai` and `mcp`. The root `cli.py` is a thin checkout entry. |
| Desktop | `desktop/native.py` exposes a fixed set of PyTauri calls. `workbench.py` handles settings and dispatch. `jobs.py` supervises workers and `projects.py` handles history, snapshots and artifacts. |
| Interface | `src/molviz/desktop/web/` contains the compiled editor, viewport and settings interface. Both the checkout and AppImages use these assets. The React development sources are separate. |
| Inputs | `structures/` resolves sources, parses coordinates and density maps and segments polymer traces. `resources/structures/` holds the bundled inputs. |
| Geometry | `geometry/` contains the portable implementation and optional C++ kernels for mesh operations. `desktop/molecule.py` builds the interactive guide. |
| Appearance | `reference/` samples images and maps measurements to scene or chain roles. |
| Programs | `ai_studio/generation/` contains Quick, model instructions, review logic and the render session. `models/` owns provider adapters, model discovery and effort settings. |
| Worker | `ai_studio/validation/` checks programs, `recovery/` handles eligible repairs, `execution/` builds and inspects scenes. `rendering/` locates Blender and selects Cycles devices. |
| Project state | `ai_studio/projects/` validates requests, snapshots inputs, verifies saved versions and prepares local edits. |
| External access | `external_agent/` prepares grants and runs MCP over stdio. The client provides its own model. |
| Distribution | `packaging/` builds the native kernels, AppImages, wheel and source kit. `dist/current` points to a local version under `dist/archive/`. |

Package-relative paths above start at `src/molviz/`. The desktop can run from compiled assets alone. The full development kit includes the editable UI and tests.

## AI Studio

1. **Import.** The desktop sends a file or accession, source type, model, chain, alternate location and optional contour settings to `ai_guide`. The host reads the selected atoms or map. A map becomes a contour before reaching Blender. The camera and viewport use that selection directly.
2. **Frame.** The guide returns geometry, anchor points, suggested views and a perspective pose. A manual view sets the camera lock. Requests carry the source version and the explicit pose. An import or selection change resets the draft view. Saved versions use their archived inputs.
3. **Prepare.** The host validates limits and permissions. Coordinates and reference regions are recorded in a private job directory. A changed source or stale reference must be reloaded. A local study carries no planner keys.
4. **Design.** Quick writes a local program. Model sends the permitted context to a configured planner and can ask a critic to review a preview. MCP accepts a script for a prepared grant. Program validation and eligible compatibility adjustments happen before scene construction.
5. **Render.** An isolated Blender process builds the scene. A separate process reopens the result with automatic script execution disabled, applies the selected Cycles settings and writes the preview. Source checks, scene information and render logs accompany the image.
6. **Review.** A version records its program, scene, preview, hashes and available evidence. Local review works without any model. Optional image critique consumes the same request budget as generation. Version selection remains editable.
7. **Export.** The worker verifies the chosen scene and renders at the requested resolution. It can use the saved scene without regenerating the design. An external grant with review enabled requires a local approval tied to the version and scene digest.

## Quick geometry

Quick adapts the path, atom and section techniques in the BioFig scripts `shapes.py`, `bio_input.py` and `layers.py`. The implementation ships in MOLVIZ. No Skill, RDKit installation or downloaded Blender add-on is loaded at runtime.

1. **Read the selection.** `structures/conformers.py` reads the chosen 3D MOL or SDF record from the [CTfile format](https://mdli.com/downloads/literature/ctfile.pdf). The source snapshot retains individual atom identities, supplied charges and bonds. For mmCIF, [sequence labels](https://mmcif.wwpdb.org/dictionaries/mmcif_pdbx_v50.dic/Items/_atom_site.label_seq_id.html) help identify gaps and [component bond orders](https://mmcif.wwpdb.org/dictionaries/mmcif_pdbx_v50.dic/Items/_chem_comp_bond.value_order.html) describe known connections. Unknown order has its own value.
2. **Prepare the guide.** The desktop and Blender share array-based atom and base geometry in `ai_studio/execution/molecular.py` and `bases.py`. Multiple bonds separate perpendicular to the view where possible. Atom centers stay fixed. Partial rings cannot supply a complete base plate.
3. **Build the scene.** `ai_studio/generation/quick.py` emits a local program. `execution/bridge.py` exposes compatible helpers. `ribbons.py` follows continuous backbone segments, and `cutaway.py` cuts only the generated envelope along a view-relative plane. The underlying source remains in a hidden mesh. A missing polymer trace can fall back to the selected atoms and their recorded bonds.
4. **Check framing.** The worker samples projected geometry for frame overflow. The report lists the affected edges. The desktop warns about clipping when the camera is locked and leaves the zoom and crop under user control. This sampling can miss small protrusions, so review the image at its intended aspect ratio.

See [Quick representations and limits](../guides/AI_STUDIO.md#read-the-geometry) and [the Blender helper API](../guides/AI_STUDIO.md#blender-python-helpers).

## State and boundaries

- **Preferences** live in the user's XDG config directory. The webview receives a saved-key indicator. A configured Model worker receives keys over standard input. Saved keys in the settings file are plaintext and must stay private.
- **Project discovery** reads AI Studio job records from the workspace when needed. Direct lookups accept one job identifier. Legacy records and unrelated directories do not become projects. The default idle input view does not repeatedly enumerate the workspace.
- **Local and external jobs** use `workflow = "ai"`. The external grant and operation identify the MCP subset. Merely knowing an ordinary job folder name grants no MCP access.
- **Model visibility** is controlled separately for measurements, reference pixels and preview review. The isolated construction worker has no provider keys or external network. The renderer can access the device resources it needs.
- **Checks** protect input identity, enforce local execution limits and expose useful evidence. They cannot decide whether an illustration supports a biological claim. The standalone evaluation framework is outside this version.

See [file layout and recovery](../guides/AI_STUDIO.md#inspect-the-project-files), [MCP permissions](../guides/MCP.md#choose-what-to-share) and [build verification](../development/STUDIO_VALIDATION.md).
