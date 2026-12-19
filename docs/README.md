# MOLVIZ Studio documentation

[**MOLVIZ Studio 1.3.1 for Linux**](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.3.1) · [User manual](guides/USER_GUIDE.pdf) · [AI Studio handbook](guides/AI_STUDIO.pdf) · [What's new](../CHANGELOG.md)

For a first figure, [launch the AppImage](guides/DESKTOP.md#standalone-linux-executable) and choose [AI Studio → Quick](guides/AI_STUDIO.md#quick-study). Import a structure, choose a reference and create a local preview. You can adjust the camera or edit a color before the final export.

## Using Studio

| Task | Guide |
|---|---|
| Launch Studio or Lite and locate the output folder | [Desktop setup and controls](guides/DESKTOP.md) |
| Match the 3D view in a local Blender render | [Compose a figure in 3D](guides/DESKTOP.md#compose-a-figure-in-3d) |
| Build layers, shaders and lighting from a reference | [Style lab and recipe v2](guides/COMPOSITION.md) |
| Sample a reference image, set a camera or recolor a saved preview | [AI Studio](guides/AI_STUDIO.md) |
| Match several local inputs to one look | [Batch studies](guides/AI_STUDIO.md#batch-studies) |
| Ask a model for custom Blender Python or retry an archived design | [Model workflow](guides/AI_STUDIO.md#first-design) |
| Let Codex write Blender Python, review a preview and export a selected scene | [External agents and MCP](guides/MCP.md) |
| Select an endpoint, model or reasoning effort | [Workspace settings](guides/DESKTOP.md#files-and-model-settings) |
| Run the same workflows from a shell | [CLI reference](guides/CLI.md) |
| Check preset origins and the text mining example | [Tutorial catalog](tutorials/CATALOG.md) and [method note](../src/molviz/resources/templates/IMPORT_METHOD.md) |

The [step-by-step user guide](guides/USER_GUIDE.md) covers the preset library, Style lab, models, batch work and MCP. Keep a copy of the [user guide PDF](guides/USER_GUIDE.pdf) and the [AI Studio PDF](guides/AI_STUDIO.pdf) for offline use.

## Developing and validating the application

| Topic | Reference |
|---|---|
| Package boundaries, frontend features and the two Blender workflows | [Architecture and interfaces](architecture/DESIGN.md) |
| How Studio turns an input into a scene | [Workflow overview](architecture/UNDERSTANDING.md) |
| Reference transfer, geometry checks and cross-input evaluation | [Studio validation](development/STUDIO_VALIDATION.md) |
| Geometry benchmarks and package size | [Performance](development/PERFORMANCE.md) |
| Native desktop verification, source archive and AppImage builds | [Build and verify](guides/DESKTOP.md#verify-or-build) |
| Scene checks and comparison suites | [Verification commands](guides/CLI.md#verification) and [scoring rubric](../src/molviz/evaluation/RUBRIC.md) |
| Bundled structures and licenses | [Source data](../src/molviz/resources/structures/SOURCES.md) |
| User-visible changes | [Changelog](../CHANGELOG.md) |
