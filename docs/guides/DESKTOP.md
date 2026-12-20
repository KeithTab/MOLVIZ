# Run MOLVIZ AI Studio on Linux

**1.5.0** · [First figure](USER_GUIDE.md) · [Scene design](AI_STUDIO.md) · [Command line](CLI.md) · [MCP](MCP.md)

## Standalone Linux executable

Use **MOLVIZ Studio** if you want one file with Blender 5.3.0. Use **Studio Lite** if you already have Blender 5.3. Both include Python 3.12, the desktop runtime, structure and map readers, reference analysis, native geometry, MCP tools and offline examples. No separate Conda environment is needed to use an AppImage.

Download one [Linux 1.5.0 executable](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.5.0) and [SHA256SUMS](https://github.com/KeithTab/MOLVIZ/releases/download/v1.5.0/SHA256SUMS) to the same folder. Open a terminal there. For Lite, use `MOLVIZ-Studio-Lite-1.5.0-linux-x86_64.AppImage` in the first line. Run the application after the checksum command reports `OK` for the chosen file.

```bash
studio=./MOLVIZ-Studio-1.5.0-linux-x86_64.AppImage
sha256sum --check --ignore-missing SHA256SUMS
chmod +x "$studio"
"$studio" --runtime-info
"$studio"
```

Use a graphical Linux x86-64 session with glibc 2.35 or later, system fonts and working graphics drivers. WSL2 can display the window through WSLg. Without FUSE the AppImage runtime may extract the application into temporary storage. Allow about 1.5 GiB for Studio or 512 MiB for Lite, separate from your project space.

Blender program execution uses an isolated Linux worker. The AppImages carry a bubblewrap helper. The host must allow the required unprivileged user namespaces. An isolation failure stops the job even for a local Quick preview. Check the Linux host policy and application log.

## Studio Lite

Open `MOLVIZ-Studio-Lite-1.5.0-linux-x86_64.AppImage`. Open the gear and select **Blender executable**. Save the path to the Blender binary itself. A blank setting uses automatic discovery. Lite leaves the existing Blender installation in place.

For an explicit command-line override, use a full executable path.

```bash
export MOLVIZ_BLENDER="/opt/blender-5.3.0-linux-x64/blender"
./MOLVIZ-Studio-Lite-1.5.0-linux-x86_64.AppImage --runtime-info
```

By default, the application checks `MOLVIZ_BLENDER`, its bundled or checkout copy, `$XDG_DATA_HOME/MOLVIZ/blender-5.3/blender`, `/opt/blender-5.3.0-linux-x64/blender`, then `blender-5.3` and `blender` on PATH. The default data home is `~/.local/share`. A CLI or MCP process needs access to Blender in its own environment.

## Workspace settings

The top bar contains **Projects**, **Import structure** and the gear for **Workspace settings**. The lower bar shows device and Blender information plus the theme control. Drag a divider to resize a panel or double-click to restore its width. On compact displays, expand a side panel when needed.

| Item | Default location or control |
| --- | --- |
| Job folders | `~/Documents/MOLVIZ`, configurable in **Workspace directory** |
| Desktop preferences | `~/.config/MOLVIZ/workbench.json` under the XDG configuration home |
| Downloaded coordinates and maps | `~/.cache/MOLVIZ/Studio/structures` under the XDG cache home |
| Version files | `<job>/output/v01/` and later numbered directories |
| Full-resolution result | `<job>/output/final/` for an exported job |

Choosing a different workspace changes which projects are visible. Copy entire job folders if you need to move them, including hidden snapshot files. The CLI can also write directly to its own output directory.

**Model services** is optional. Choose a planner, specify an endpoint and model ID, and enter an API key only if your service requires one. A separate image critic is optional. Saved keys are local plaintext in the private settings file. Protect that file, avoid syncing it and remove unwanted credentials through the settings dialog. See [sharing controls](AI_STUDIO.md#what-leaves-the-computer).

## Moving from 1.3.1

Open the new application and confirm the same workspace in the gear menu. AI Studio jobs, including external projects, appear in **Projects**. Search by name, status or input. Clear the Favorites filter if a job is missing.

| Previous entry | Current behavior |
| --- | --- |
| AI Studio | Opens directly. Quick, Model and MCP share the same review and export controls. |
| Library | **Projects** lists AI Studio jobs, previews and favorites. |
| Local Studio, presets and Style lab | Use Quick for a new local scene. An old recipe needs its original application. |
| Batch studies, Brief planner, Method mining and Evaluation | These separate tools and their CLI actions were removed. Preview checks and optional model reviews remain in the active job. |
| A direct path to an older MCP executable | Point the client to the new executable when ready and restart that client. See [connection instructions](MCP.md#connect-once). |

Studio skips earlier non-AI projects and leaves their files intact. For exact recipe behavior, use the archived `dist/archive/v1.3.1/MOLVIZ-Studio.AppImage` if present or obtain the [1.3.1 release](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.3.1). Keep older work separate when experimenting with previous versions. There is no automatic recipe conversion.

## Run from source

Use a writable checkout with Conda on PATH and unprivileged `bubblewrap` installed. On the development workstation, load Miniforge with `module add Miniforge3/25.3.0-3`. Then run from the project root.

```bash
bash setup.sh
.conda/molviz/bin/molviz --version
.conda/molviz/bin/molviz studio
```

Setup uses `.conda/molviz` and `.tools/` for the local environment and Blender. It installs the package from the checkout. The compiled UI is included, so opening the desktop requires no Node server. `./MOLVIZ-Studio.sh` is also available as a development launcher.

## Verify or build

See [build and verification](../development/STUDIO_VALIDATION.md) for dependencies, tests and the native desktop trial. From a configured checkout, build both editions and verify the versioned files.

```bash
.conda/molviz/bin/python packaging/build_appimage.py --variant both
.conda/molviz/bin/python packaging/build_bundle.py
(cd dist/current && sha256sum --check SHA256SUMS)
```

Pass `--variant standalone` or `--variant lite` to create a single edition. The build writes versioned files to `dist/archive/v1.5.0/` and updates the local launcher at `dist/current/MOLVIZ-Studio.AppImage`. Copy the versioned file when moving to another machine.
