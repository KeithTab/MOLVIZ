# Command-line guide

MOLVIZ 1.5.0 has three entry points. Use `studio` to open the desktop, `ai` for one AI Studio project and `mcp` for project access and the local server. The examples use Bash from the folder containing the [downloaded executable](DESKTOP.md#standalone-linux-executable). For a local build, set `studio` to `"$PWD/dist/current/MOLVIZ-Studio.AppImage"` instead.

```bash
studio="$PWD/MOLVIZ-Studio-1.5.0-linux-x86_64.AppImage"
"$studio" --cli --help
"$studio" --cli ai --help
"$studio" --cli mcp --help
```

For a source installation, replace `"$studio" --cli` with `.conda/molviz/bin/molviz`. When using Lite, make [Blender 5.3](DESKTOP.md#studio-lite) available to the shell. Use a new or empty `--out` directory each time. The CLI writes `session.json` directly into that directory. Desktop jobs put the equivalent files inside `output/`.

## Review and export

```bash
"$studio" --cli ai --quick --input 1AKI.cif --preview-only --out ./lysozyme
```

Inspect `lysozyme/v01/render.png` and `lysozyme/v01/scene.json`. Once you like the result, render that saved scene at the requested size and sample count.

```bash
"$studio" --cli ai --export ./lysozyme --version-id v01 \
  --resolution 1600 900 --samples 16 --out ./lysozyme-final
```

The finished PNG, Blender file, program, scene description and provenance are in `lysozyme-final/final/`. Omit `--preview-only` on a new Quick or Model design if you want the CLI to proceed directly to its final render. The desktop starts with review enabled.

## Choose the input

- Use `--input` with a local file, bundled filename or accession. File suffixes identify PDB, mmCIF, 3D MOL/SDF and MRC/MAP. Use `--source mmcif` for an accession that requires mmCIF. An uncached accession downloads data.
- Coordinate selection defaults to `--model 1 --chain '*' --altloc A`. Quote the wildcard to avoid shell expansion. `--model` selects a structural model. Configure a language model with `--model-config`.
- For a local 3D MOL or SDF, `--record 2` selects the second molecule. This is an alias of `--model 2`. The default is 1. Use `--source mol` if the file has no recognizable extension. Leave the chain at `*`. The same record flag works with `mcp prepare`.
- For a map, choose `--isovalue` in the map's units and an integer `--stride` from 1 to 64. The bundled example below is a synthetic map.
- For a locked view, give `--camera pose.json` a JSON object with `direction`, `lens` and `view` copied from a locked project's `settings.camera` in `session.json`. Keep the aspect ratio consistent across previews and exports.

```bash
"$studio" --cli ai --quick --input 1D3Z --model 2 --chain A \
  --form ribbon --ink --preview-only --out ./ensemble
"$studio" --cli ai --quick --input myoglobin_model.mrc \
  --isovalue 0.65 --stride 1 --device cpu --preview-only --out ./contour
```

### Quick representations

| `--form` | Display |
| --- | --- |
| `auto` | Choose from the structure and assigned reference channels. |
| `ribbon` | Structured ribbons, nucleotide plates and existing non-water groups. |
| `trace` | Interpolated tubes with beads at Cα and C4′ anchors. |
| `cutaway` | Backbones inside a section of the approximate envelope. |
| `surface` | Approximate geometry from the selected coordinates. |
| `sticks` | Ball and stick for a standalone molecule. Polymer chains retain ribbons. |
| `atoms` | Atomic volumes. With a standalone molecule this gives **Space filling**. |

```bash
"$studio" --cli ai --quick --input 1MBO --form cutaway --preview-only --out ./section
"$studio" --cli ai --quick --input 1LMB --form trace --preview-only --out ./backbone
```

With your own 3D data, try `"$studio" --cli ai --quick --input ./molecules.sdf --record 2 --form sticks --preview-only --out ./second`. A map always uses its contour. Polymer styles fall back to available atoms or hetero groups when anchors are absent. Use `--reveal-hetero` to add viewing windows near existing multi-atom groups on a surface. See [geometry conventions](AI_STUDIO.md#read-the-geometry).

## Sample a reference

Use `--reference image.png` up to three times. For specific roles or crops, save this as `regions.json` beside your own `illustration.png`. The two named chains are present in the bundled `1LZH` structure.

```json
[
  {"path": "illustration.png", "region": [0, 0, 0.5, 1], "roles": ["palette"], "target_chain": "A"},
  {"path": "illustration.png", "region": [0.5, 0, 0.5, 1], "roles": ["palette"], "target_chain": "B"},
  {"path": "illustration.png", "roles": ["lighting", "material", "background"]}
]
```

```bash
"$studio" --cli ai --quick --input 1LZH --reference-spec regions.json \
  --preview-only --out ./two-chains
```

Regions use normalized `[left, top, width, height]` measured from the upper left. Paths resolve relative to the JSON file. The total across both flags is three samples. Per-chain roles are `palette`, `material` and `representation`. Scene roles also include `lighting`, `background`, `depth` and `framing`.

## Rebuild or transfer

```bash
"$studio" --cli ai --restyle ./lysozyme --version-id v01 \
  --form surface --preview-only --out ./surface
"$studio" --cli ai --reuse ./lysozyme --version-id v01 \
  --input 1MBO --preview-only --out ./transfer
```

- `--restyle` makes a new local study from archived coordinates. Supply any new reference choices explicitly.
- `--reuse` applies a stored Blender program to another input. Inspect assumptions about chain names and ligand availability.
- `--refine` takes an earlier output directory, a brief or reference and a model configuration. It uses the provider to edit the design.
- `--recover ./failed/rejected-01.txt` retries an eligible failed first design locally. Read the text before recovery and give the result its own `--out` folder.

## Configure a model

In the desktop, enter credentials directly in **Workspace settings**. For CLI use, start with the [example role configuration](../../src/molviz/resources/templates/models.example.json). Replace the model and endpoint with ones available to you. Keep credentials out of the file and command history. A hosted CLI role can reference a key using `api_key_env`. An OpenAI-compatible local server can use a configuration like this one.

```json
{"planner":{"provider":"compatible","endpoint":"http://127.0.0.1:11434/v1","model":"YOUR_LOCAL_MODEL_ID"}}
```

Save your settings in `models.json` before running the command. It sends a real request to your configured service. Hosted models may charge for usage.

```bash
"$studio" --cli ai --input 1MBO --model-config ./models.json \
  --brief "Use a pale background and a teal ribbon. Keep deposited groups visible." \
  --calls 3 --minutes 12 --preview-only --out ./designed
```

Use `--send-references` to allow thumbnail sharing. `--review` permits visual feedback on previews. `--detail-review` with `--review` allows one extra crop in the last planned review. For a supported DeepSeek configuration, `--effort` and `--critic-effort` accept `none`, `low`, `high` and `max`. The second flag requires review and a separately configured critic.

| Option | Default | Accepted values |
| --- | --- | --- |
| `--resolution` | 1920 1080 | Each side 64–4096 |
| `--samples` | 16 | 1–512 |
| `--device` | auto | auto, cuda, optix, cpu |
| `--rounds` | 3 | 1–5 planned review rounds |
| `--calls` | 6 | 1–12 requests including lookups and repairs |
| `--minutes` | 15 | 1–90 minutes |

For an external client, follow the [MCP guide](MCP.md). The server uses its own per-project permissions and preview attempt limits.
