# Use Codex with AI Studio

[**MOLVIZ Studio 1.3.1 · Linux**](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.3.1)

Use **AI Studio → MCP** to let an external client design a Blender scene for one prepared project. You can launch Codex from Studio or copy instructions into a connected client. The MCP server runs locally over standard input and output. Blender builds and renders the scene on this machine.

The client selects the model, manages sign-in and accounts for usage. Studio makes zero internal model requests in this mode. A hosted client can still transmit the brief, tool results and permitted images to its provider and incur charges. You can leave Studio's **Model services** empty. For a fully local first image, choose [Quick](AI_STUDIO.md#quick-study).

## Create a figure

1. Open **AI Studio → MCP**. Load a structure and choose a model and chain. Use **Camera suggestions** or orbit, zoom and pan. Adjusting the view enables **Lock 3D camera**. Turn it off to allow new framing.
2. Attach up to three references or samples. Select **Scene · All channels** under an image to crop it or narrow its influence. A target chain can receive color, finish and shape style independently.
3. Set **Share reference thumbnails** and **Share render previews** separately. Both start off. Keep **Review before export** on to reserve the final decision for yourself.
4. Choose **Review rounds**, **Preview attempts**, **Minutes per task**, samples and output size. Try 3 rounds, 4 attempts, 15 minutes and 16 samples. With preview sharing off, Studio's instructions request one successful preview for your own review.
5. Describe the figure and press **Prepare project**. A reference alone is also sufficient. Try this brief.

> Keep the camera I chose. Use the cropped sample for a soft teal finish. Show the whole protein and any multi-atom hetero groups already present. If a group is hidden, use a small transparent window. Leave the background pale. Stop for my review.

The new **Shared project** panel lists the grant. **Waiting** means the snapshot is ready. Moving this guide now changes only the viewer. Use a new project to change the submitted camera, scope or sharing choices.

### Launch Codex from Studio

Use **Start Codex** if available. The button requires an installed, signed-in Codex CLI. Studio starts an ephemeral [noninteractive Codex run](https://developers.openai.com/codex/noninteractive/) with a read-only session, the CLI's default model and a temporary working directory. It ignores user configuration for this run and configures the MOLVIZ connection for this project ID only. This path needs no persistent MCP registration.

The launch disables shell, app, web and general image tools in the client. All scene building goes through the local MOLVIZ tools. Keep Studio open during the run. The launcher also limits the lifetime of this Codex process to the chosen minute budget. Completed previews remain in Library after a timeout. To use a particular client configuration or model, use the manual connection below.

### Connect once

For ongoing conversations, expand **Connect Codex**. Copy the setup command and run it once in a Linux terminal. If already connected, check `codex mcp get molviz`. The following example assumes you have [downloaded Studio](DESKTOP.md#standalone-linux-executable), made it executable and moved it to a permanent location. Run the commands in that folder. For a local build, set `studio` to the absolute path of `dist/current/MOLVIZ-Studio.AppImage` instead.

```bash
studio="$PWD/MOLVIZ-Studio-1.3.1-linux-x86_64.AppImage"
workspace="$HOME/Documents/MOLVIZ"
codex mcp add molviz -- "$studio" --cli mcp serve --workspace "$workspace"
codex mcp get molviz
```

Choose the workspace shown in Settings. Without `--workspace` the server reads the current preference at startup, falling back to `~/Documents/MOLVIZ`. From a source installation, use the absolute path to the environment's `molviz` executable and omit `--cli`. Studio Lite needs [Blender 5.3](DESKTOP.md#studio-lite) in the server environment.

Start a new Codex session after registration or a tool update. Use `/mcp` to verify that **13 tools** are available. An older session may still show the six tools from 1.3.0. Under **Use a connected MCP client**, click **Copy instructions** and paste the text into that session. The client starts the service on demand. Other stdio clients can use the command and arguments after `--`. See [Codex MCP configuration](https://developers.openai.com/codex/mcp/).

## Choose what to share

| Permission | With the switch off | With the switch on |
|---|---|---|
| Share reference thumbnails | Brief, selected appearance measurements and any chosen chain identifier | Also the visible contents of each sampled area as a reduced PNG |
| Share render previews | A local preview with aggregate geometry evidence for the client | The client can fetch reduced previews, request three native details and compare visual measurements |
| Review before export | The client may export any successful version | The local user approves one verified scene before export |

Removing metadata leaves visible text and labels in the selected pixels. Inspect the selection before sharing it. The server keeps source files and raw coordinates local. The final status can include the local output directory and artifact names.

## Review and export

- **Review in Studio** using **Preview**, **Compare**, **Detail** and **Preview report**. Pick a completed version. **Export v01**, for example, approves and renders that exact version locally on the prepared project. It preserves the saved camera and resolution. Check the final PNG before using it.
- **Authorize an agent export** from a separate local terminal with `mcp approve` as shown below. This records the version and saved scene digest. Ask the agent to call `molviz_export` for that version and poll status. An approval for v01 cannot export v02. Approval is a local user action.
- **Allow automatic export** by turning **Review before export** off before preparing the project. This permission is independent of image sharing. If the agent cannot see previews, only you can judge the rendered images.
- **Continue an existing scene** by opening a saved version in AI Studio, choosing **MCP** and enabling **Edit the selected scene** before preparing a new grant. The local worker verifies and copies the selected scene and program. The client receives a summary of available parts. It can submit an edit against `base_version="source"`. With the option off, the worker uses the saved coordinates for a new design.
- **Revoke access** when done. Stop an active render first. Revocation closes further tool access to that ID and keeps the project in Library. It cannot recall data a client already received.

## Tool sequence

All tools take `project_id`. Treat it as private. A server registered for a workspace can operate on its open grants by ID. A service started with `--project-id` accepts only that grant. Neither provides a library listing, arbitrary file reader, input selector, permission switch or approval tool.

| Tool | Use |
|---|---|
| `molviz_context` | Start here. Read the brief, camera lock, limits, Blender bindings, reference roles and allowed images. Check for `base_version="source"`. |
| `molviz_structure` | Inspect indexed chains, backbone counts, segments, deposited or estimated secondary structure, hetero group counts, explicit bonds and contour size. Set `offset` to the returned `next_offset` to read the next 64 chains. |
| `molviz_views` | List applicable framing suggestions. A locked camera returns an empty list of alternatives. |
| `molviz_validate` | Check script syntax, policy and some compatibility fixes without running Blender or spending an attempt. Runtime failures are still possible. |
| `molviz_quick_preview` | Optionally create an editable local starting point. Choose `form` and `view`. Set `ink=true` for illustrated edges or `reveal_hetero=true` for cutaways. This consumes one attempt and uses measured style only. |
| `molviz_preview` | Submit a complete Blender Python program or an incremental edit with `base_version`. Each submission consumes one attempt, including a failed build. |
| `molviz_status` | Poll with `wait_seconds` from 0 to 10. Read status, versions, remaining attempts, approval and failure diagnostics. |
| `molviz_report` | Read aggregate geometry checks. Image measurements and comparison notes require preview sharing. |
| `molviz_view` | Fetch a reduced PNG of a completed version with preview sharing enabled. |
| `molviz_compare` | Compare two reviewed versions of this project. A negative change means the measured cue moved closer to its reference. |
| `molviz_detail` | Render a native crop at normalized `x,y` from the top left. Preview sharing allows up to three requests of at most 512 × 512 per project. |
| `molviz_export` | Render a chosen, authorized version at output resolution. Poll until completed. |
| `molviz_cancel` | Cancel the active render launched by this server connection. Completed versions are preserved. |

**Large structures.** Start with `molviz_structure(project_id)`. A 72-chain input returns indices 0–63 and `next_offset=64`. Call again with `offset=64` for indices 64–71. A null `next_offset` ends the list. You can start directly at an index of interest.

For new checked scenes, `molviz_report` returns `support.unmatched_chains` and `support.partial_chains` across the whole input. Up to 64 rows in `support.chains` prioritize the lowest fractions of nearby samples and use original indices. Address each one with `chain_ids[row["index"]]` in Blender. Chain names for these checks appear locally. Verify the intended selection before adding anything. Partial views and shared surfaces need interpretation.

Only one render can run per connection at a time. A project lock also prevents different clients from writing the same scene concurrently. **Review rounds** is guidance for the client. **Preview attempts** limits local submissions. Neither limits the client's own model tokens or service requests. Geometry proximity and ray tests are diagnostics. They cannot establish chemical identity, binding or biological relevance.

## Prepare a project without the desktop

Use the same local launcher and workspace as above.

```bash
"$studio" --cli mcp prepare --workspace "$workspace" \
  --input 1MBO --brief "Teal surface with soft light on white" \
  --resolution 1600 1000 --samples 16 --rounds 3 --attempts 4 --minutes 15
```

Give the returned ID to the connected client. Optional flags include `--camera pose.json`, repeated `--reference`, [`--reference-spec`](CLI.md#sample-a-reference), `--share-references`, `--share-previews` and `--auto-export`. To use a saved version, replace `--input 1MBO` with `--from-scene /path/to/output --version-id v02`. Point to the directory containing `session.json`.

After reviewing the actual preview, replace the placeholder and version. Ask the client to export before revoking.

```bash
project_id='mcp-REPLACE_WITH_YOUR_PROJECT_ID'
"$studio" --cli mcp approve "$project_id" v01 --workspace "$workspace"
# After the chosen export has completed
"$studio" --cli mcp revoke "$project_id" --workspace "$workspace"
```

## Troubleshooting

- **Missing tools** — check the registered path and workspace, then restart the client. To replace an old registration, run `codex mcp remove molviz` and register again. Removing the registration keeps the local project files.
- **Project unavailable** — check the ID, matching workspace and open grant. An ordinary Library job or revoked grant is unavailable to MCP.
- **No image in chat** — check the two sharing switches and the client's image capabilities. Without preview sharing, inspect the result in Studio.
- **No attempts left** — select a successful version or prepare a new grant. A script repair consumes a new attempt. Use `molviz_validate` before resubmission.
- **Isolation or GPU failure** — check the [Linux requirements](DESKTOP.md#standalone-linux-executable), then try Automatic or CPU. Studio keeps an explicitly requested GPU backend strict.
