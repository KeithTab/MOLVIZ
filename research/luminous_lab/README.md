# Luminous Lab project reconstructions

## Verified playlists

The three public YouTube playlist pages were retrieved on December 7, 2026. The video cards were read in display order and checked against each page's video count. Descriptions were extracted from individual watch pages, including uploader and chapter timestamps where supplied. In total there are 43 positions, 36 distinct videos, and two guest uploaders. The inventory preserves the playlist order, including chemistry L7 before L6 and biochemistry L15 before L14. [Ordered inventory and measurements](evidence.json)

| Playlist | Entries | Finished work studied |
|---|---:|---|
| [Design](https://www.youtube.com/playlist?list=PLfj1PQIVob0VAbATkr6uWBi96bHUA1KU8) | 4 | Journal cover, blooming protein illustration and a molecule for a 3D presentation. The fourth entry is a brick-instancing tutorial by Joey Carlino. |
| [Blender for Chemists](https://www.youtube.com/playlist?list=PLfj1PQIVob0X0abyWkup1SY5eC-sgaTQL) | 15 | Glass flask with liquid, a rack with four filled tubes, and transparent figure composition with an outline or a cast shadow. |
| [Blender for Biochemists](https://www.youtube.com/playlist?list=PLfj1PQIVob0W_xGxBEbmDg5Pib8VTcgLG) | 24 | A surface section showing the interior, surface and ribbon together, and a flexible schematic duplex. The scripting introduction is by Darkfall. |

The first cover lesson is entry 1 in Design. Its practical sequel is entry 14 in Chemistry and entry 22 in Biochemistry. The design workflows below group shared lessons by project. Basic import lessons and additional projects such as the Petri dish are indexed. The DNA model is explicitly schematic.

## Design

**Journal cover, parts 1 and 2.** The first lesson compares published designs, including minimalist and low-poly examples. The practical sequel sets up a cover template, decorates an active site, adjusts the camera and prepares a client mockup. The supplied CALB Blender file was opened with automatic script execution disabled. It was saved by Blender 3.1.7, with a 2480 × 3508 perspective camera, a 130 mm lens, automatic sensor fit and f/0.5 depth of field. Two lamps are present, a warm point and a yellow-green sun. Its geometry node tree includes surface point distribution, proximity and instancing. A 248 × 350 Cycles proof revealed a cyan focal region surrounded by warmer, darker material. The Blender file SHA-256 and scene settings are recorded in the inventory. [Introduction](https://www.youtube.com/watch?v=0W27KXKhjqQ) · [Practical cover lesson](https://www.youtube.com/watch?v=oZcKtpPzS8U) · [Creator's project](https://www.dropbox.com/s/ux6ge2gooacuzum/cover_calb_share.blend?dl=0)

**Two transferable compositions.** Journal cover reserves space above a whole protein. On 1MBO, the clearance changes from 21.42% to 32.21% when the masthead setting is enabled. Active-site macro follows the close composition in the saved file. It centers on a single deposited HEM, cuts the surface along the viewing direction, and colors atom glyphs in 4 Å bands from the ligand centroid. The 23 Å horizontal field, five-color palette and local light are MOLVIZ choices. The outer protein can cross the frame. The user's interactive camera takes priority. Both render the imported structure at its deposited scale. The distance bands indicate distance to HEM.

In the macro control, all geometry and camera settings were held constant. Switching on the local light raised the center-to-edge display luma ratio from **1.67 to 2.34**. The author's proof measured **2.63**. Each value compares mean Rec. 709 weighted RGB sample values inside a normalized radius of 0.22 with those outside 0.45. This measures compositional emphasis across different proteins.

**Blooming illustration.** In the artist's chapter list, motif preparation starts at 03:10, emitter animation at 07:18 and depth of field at 15:51. The reconstruction samples the cartoon surface by triangle area and places 220 normal-oriented instances of one original five-petal mesh. Their scale is keyed at frames 1 and 36. The two renders differed by more than 0.08 in at least one RGB channel at 6,590 pixels. This is an illustration experiment in the source checkout. [Blooming proteins](https://www.youtube.com/watch?v=PSXJ4Xht0qU)

**Presentation model.** The author's workflow moves from Avogadro to Blender and then into PowerPoint. We tested the Blender interchange stage with a deposited ligand. A temporary binary glTF round trip preserved all 54 HEM atom/bond meshes and five materials, with a measured bounds error below 0.001 Å. Playback of PowerPoint's Morph transition was not tested. [3D molecule presentation](https://www.youtube.com/watch?v=CnCLATU_ddk)

## Chemistry

The glassware lessons develop an assembly over multiple videos. The flask reconstruction uses a glass wall with finite thickness, a separate fluid body and a cork support. Turning on the fill changed 9,950 lower-half pixels and eight upper-half pixels at 240 × 300. The rack reconstruction cuts four bores in its top plate, seats one hollow test tube in each, and varies the fill height. Switching on the four fills changed 3,300 pixels at 320 × 240 on white. Refractive indices, fill heights and lighting powers were chosen for the controls. [Beaker and tubes](https://www.youtube.com/watch?v=fD2xBTOKtsE) · [Rack](https://www.youtube.com/watch?v=MbdOEDcNBM4) · [Flask](https://www.youtube.com/watch?v=LUqZVXc628c)

The finishing lesson addresses outlines, a shadow catcher and transparency. Outlined plate uses an exterior ink contour and transparent film. Contact shadow adds a shadow-only plane tangent to the molecular bounds under studio lighting. In the matched 432 × 243 render, 16,181 previously clear pixels outside the molecular silhouette acquired alpha above 0.12. This allows a soft shadow to travel with the PNG when placed on a page. [Figure composition](https://www.youtube.com/watch?v=2A7IYUKozl0)

## Biochemistry

The interior-view lesson separates the surface and the active-site materials. The cutting lesson adds an intersection material at 07:47 and a ribbon at 11:03. Section material preserves an identifiable HEM behind a capped surface cut. On 1MBO, the ligand was the first object hit by 42 of 43 camera rays to its atom centers, versus 8 with the uncut surface. Fold inside surface uses the same protein twice, once as a truncated atom surface and once as an intact backbone cartoon. Its section plane follows the user's view through the middle of the fold. On 1ORC, enabling the cartoon changed 5,591 pixels in the matched render. [Interior view](https://www.youtube.com/watch?v=8fh7cq9DIOU) · [Surface cutting](https://www.youtube.com/watch?v=FqV74NGyv-8)

The independent duplex uses a single ladder module with an Array followed by Simple Deform. The arrays remain editable. An 18-pair template was rendered straight and then with 1.75 turns at the same camera. The deformation changed 10,116 pixels. The pitch and colors are illustration settings. [Flexible DNA](https://www.youtube.com/watch?v=kHUusPG0o1g)

## Reproduction

Run from the repository root. The indexer supports live retrieval, saved playlist/watch HTML named by ID through `--html-dir`, or full yt-dlp JSON per playlist through `--info-dir`. A missing entry or an incomplete list produces a nonzero exit.

```bash
.conda/molviz/bin/python research/luminous_lab/index.py
blender_bin=.tools/blender-5.3.0-linux-x64/blender
for study in controls style_controls glassware design_projects bench_and_duplex; do
    "$blender_bin" -b --factory-startup --python-exit-code 1 --python "research/luminous_lab/$study.py"
done
```

To inspect the author's downloaded project, pass its path and a destination for the measured JSON. The proof image is created in a temporary directory.

```bash
"$blender_bin" -b --factory-startup --disable-autoexec /path/to/cover_calb_share.blend \
    --python-exit-code 1 --python research/luminous_lab/inspect_cover.py -- /tmp/cover-metadata.json
```

All measurements used Blender 5.3.0 on Linux with Cycles CPU. Research renders, the reference project and GLB experiments are excluded from the Studio distribution. Studio ships six parameterized looks that can render the user's own coordinates.
