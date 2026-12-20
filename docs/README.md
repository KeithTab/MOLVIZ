# MOLVIZ documentation

**AI Studio · Linux 1.5.0** &nbsp; / &nbsp; [Download for Linux](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.5.0) · [Project overview](../README.md) · [Change log](../CHANGELOG.md)

## Start here

- [Illustrated user guide](guides/USER_GUIDE.md) · [PDF](guides/USER_GUIDE.pdf) — import, frame, sample a reference, make a preview, compare and export.
- [Quick geometry](guides/AI_STUDIO.md#read-the-geometry) · [3D molecule records](guides/USER_GUIDE.md#model-a-small-molecule) — choose a view, understand the drawing conventions and inspect the source in Blender.
- [Linux installation and migration](guides/DESKTOP.md) — choose Studio or Lite, locate Blender, configure storage, build locally and open previous work.
- [Scene design handbook](guides/AI_STUDIO.md) · [PDF](guides/AI_STUDIO.pdf) — control appearance, use an optional model, manage sharing, recover a scene and inspect Blender output.

## Connect and automate

| Task | Guide |
| --- | --- |
| Make a local preview from the shell, revise a scene or export a particular version | [Command line](guides/CLI.md) |
| Work with Codex or another external client | [MCP project access and tools](guides/MCP.md) |
| Identify the bundled inputs and the illustrative density map | [Coordinate sources](../src/molviz/resources/structures/SOURCES.md) |

## Maintain the application

- [Architecture](architecture/DESIGN.md) maps the desktop, command line and local Blender workers.
- [Build and verification](development/STUDIO_VALIDATION.md) describes the retained checks, inputs and limits of the 1.5.0 trials.
