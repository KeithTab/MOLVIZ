# MOLVIZ Studio documentation

Download [MOLVIZ Studio 1.2.0 for Linux](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.2.0). These guides cover both AppImages and the public checkout. Start with the [desktop guide](guides/DESKTOP.md) to import a structure, adjust its camera and render a figure.

## Using Studio

| Task | Guide |
|---|---|
| Launch Studio or Lite and locate the output folder | [Desktop setup and controls](guides/DESKTOP.md) |
| Match the 3D view in a local Blender render | [Compose a figure in 3D](guides/DESKTOP.md#compose-a-figure-in-3d) |
| Build layers, shaders and lighting from a reference | [Style lab and recipe v2](guides/COMPOSITION.md) |
| Ask a model to write a Blender program or recover a previous design | [AI Studio](guides/AI_STUDIO.md) |
| Select an endpoint, model or reasoning effort | [Workspace settings](guides/DESKTOP.md#files-and-model-settings) |
| Run the same workflows from a shell | [CLI reference](guides/CLI.md) |
| Check preset origins and the text mining example | [Tutorial catalog](tutorials/CATALOG.md) and [method note](../src/molviz/resources/templates/IMPORT_METHOD.md) |

The [AI Studio PDF](guides/AI_STUDIO.pdf) illustrates version 1.1. The [earlier user guide](guides/USER_GUIDE.md) and [companion PDF](guides/USER_GUIDE.pdf) describe the public 0.13.0 workspace. Use the current Markdown guides for launcher paths and build instructions.

## Developing and validating the application

| Topic | Reference |
|---|---|
| Package boundaries, frontend features and the two Blender workflows | [Architecture and interfaces](architecture/DESIGN.md) |
| How Studio turns an input into a scene | [Workflow overview](architecture/UNDERSTANDING.md) |
| Geometry benchmarks and package size | [Performance](development/PERFORMANCE.md) |
| Native desktop verification, source archive and AppImage builds | [Build and verify](guides/DESKTOP.md#verify-or-build) |
| Scene checks and comparison suites | [Verification commands](guides/CLI.md#verification) and [scoring rubric](../src/molviz/evaluation/RUBRIC.md) |
| Bundled structures and licenses | [Source data](../src/molviz/resources/structures/SOURCES.md) |
| User-visible changes | [Changelog](../CHANGELOG.md) |
