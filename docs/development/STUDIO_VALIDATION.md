# Build and verification

Use the [Linux setup guide](../guides/DESKTOP.md#run-from-source) to create the dedicated environment. The public checkout includes the compiled UI. Use the [packaged application checks](#packaging) to verify a download. Rebuilding the UI and running the full suite require the separate development checkout with `frontend/` and `tests/`.

## Developer checks

From the project root, use the local Linux Node installation and the locked frontend dependencies when editing React. Rebuild the web assets before running the Python suite, which also inspects the shipped UI.

```bash
(cd frontend && npm ci && npm run build && npm test)
py=.conda/molviz/bin/python
"$py" -m pip check
"$py" -m pytest -q
"$py" -m molviz --help
```

On a graphical Linux host, run `"$py" tests/desktop_smoke.py --out "$PWD/out/desktop"`. On a headless builder with a configured Xvfb installation, use the following command. The harness creates an isolated workspace, mocks the model list and performs real Blender jobs. X11 utilities and ImageMagick provide optional window captures.

```bash
xvfb-run -a -s "-screen 0 1800x1080x24" "$py" tests/desktop_smoke.py   --out "$PWD/out/desktop"
```

Use `--layout-only` for a shorter UI pass. Check `verification.json` in the generated run directory. Run the full trial after changes to framing, reference handling, review, project restoration or export.

## Packaging

The AppImage builder expects Linux x86-64, a configured environment, Miniforge on PATH, C and C++17 compilers, unprivileged `/usr/bin/bwrap`, `strip`, `ldd`, `dpkg-query`, desktop runtime packages and `mksquashfs` with Zstandard and XZ support. The first build can download checksum-pinned components. Use [the build commands](../guides/DESKTOP.md#verify-or-build) from the checkout.

The [source manifest](../../packaging/build_bundle.py) selects the source kit. The [wheel configuration](../../pyproject.toml) limits runtime data. The wheel uses the portable geometry implementation. Both AppImages also include compiled mesh kernels. The standalone variant includes Blender and the Lite variant discovers an external executable.

Test the actual binary from a directory outside the source tree with a clean profile, no project `PYTHONPATH` and a fresh output directory. Give `app` the absolute path of the executable.

```bash
"$app" --runtime-info
"$app" --cli ai --quick --input 1MBO --device cpu --samples 2   --resolution 640 360 --preview-only --out ./preview
test -s ./preview/v01/render.png
test -s ./preview/v01/scene.blend
test ! -e ./preview/final
"$app" --cli mcp --help
```

## Input coverage

The following checks were run for Linux 1.5.0. They exercise distinct inputs and handoffs. The visual outcome still needs a human decision for each actual figure.

| Case | Verified behavior |
| --- | --- |
| Myoglobin · 1MBO | Fresh workspace, 3D guide, saved version, reuse and a separate 43-atom non-water selection with no protein trace |
| Protein and DNA · 1LMB | Four chains, single-strand filter, 219 combined trace sites, locked perspective, reference crops, CUDA preview, edit, 1280 × 720 export and reopening |
| mmCIF · 1AKI | Standalone preview, separate export and Blender reopening a saved 640 × 480 scene. The documented CLI sequence also produced a 1600 × 900 image. |
| Nucleic acids · 1BNA, 1EHZ, 6TNA | DNA and RNA, canonical and modified residues, complete ring plates, backbone beads and locked views |
| Multimer · 6M52 | Section through a 24-chain assembly with 33,302 source atoms and 4,104 backbone sites |
| Small molecules · CFF, GLC, ATP | Existing 3D conformers, charged atoms, element colors, bond orders, space filling, snapshot reuse and Lite rendering |
| Record and framing | V2000 and V3000 input, second record, retained charges and edges in Blender, and a locked crop warning after enlarging the atom display |
| Connected PDB without a trace | Checked a 43-atom selection with 50 links under both `ATOM` and `HETATM` handling |
| NMR ensemble · 1D3Z | Model number 2 in Quick and a three-round Model exercise |
| Sparse Cα input · 1LZH | Separate reference regions for chains A and B plus a whole-scene sample |
| Synthetic MRC map | Desktop contour controls and Lite using external Blender on CPU |
| Older workspace | Exported a 1.4.0 preview and rebuilt another study from its saved coordinates. The original files retained their checksums. |

## Review and access checks

- **Desktop** — the native WebKit trial covered WebGL2, light and dark themes, 1440 × 900 and 860 × 620 layouts, provider controls with test credentials, close protection, reference editing, comparison, saved programs, favorites, search and rebuilding. Both AppImages also opened and closed in separate test sessions.
- **Model** — a deterministic loopback endpoint answered six requests. Blender rendered three CUDA previews. The configured reviewer selected v03 and the session paused before export. This tests protocol and control flow. Provider availability, billing, latency and design quality were outside the trial.
- **MCP** — a private stdio client discovered 13 tools, ran Quick with `cutaway`, `trace` and `sticks` on locked views, polled the previews, confirmed refusal of unapproved export and checked revocation. The test left the user's client registration unchanged.
- **Regression** — 332 Python tests, 7 subtests and 21 frontend tests passed in the development checkout. The automated checks cover data and workflow behavior. Review the images separately for visual quality.

Use fresh project directories and synthetic or redistributable inputs for repeat runs. Do not include API keys, private reference files or user workspaces in packages.
