# Luminous Lab protein surface section

1. **Collect.** The author's surface-cutting tutorial demonstrates a section through a protein representation. [Cutting a protein surface with bool tool](https://www.youtube.com/watch?v=FqV74NGyv-8)
2. **Map.** Map the section to a plane in centered structure coordinates and retain the heme as a separate atom selection.
3. **Filter.** Build molecular geometry from the deposited structure and a procedural plane definition. The manifest declares the deliberate section.
4. **Rebuild.** Start with per-element van der Waals spheres. Use a plane directed along the view at an offset of −2 Å. Split intersecting faces, remove the front half-space and fill the boundaries of the intersected atom glyphs.
5. **Inspect.** A first shader-only clip produced black areas between overlapping spheres. Replacing it with capped mesh sections removed the black surface. The resulting interior shows the ligand and colored planar atom sections.
6. **Freeze.** The standalone biochemistry_section_v1 recipe records the cut, cap material, light background and optional ligand highlight.
7. **Reuse.** The annotation takes a normal and offset for any supported space-filling protein. Blender keeps the original source mesh as an internal data block for checking the atom centers.
8. **Deliver.** Render biochemistry_section_v1 and reopen the exported scene.blend. Its regression checks the cap faces and visibility of the selected ligand.
