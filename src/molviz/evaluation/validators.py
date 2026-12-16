"""Blocking checks against independently selected source atoms and active scene."""

import json
import math
from collections import Counter
import bpy
from mathutils import Vector


def validate_scene(structure, recipe):
    scene = bpy.context.scene
    allow_crop = not recipe["constraints"]["no_clipping"] and bool({"view", "site_width"} & recipe["camera"].keys())
    cropped = False
    objects = [
        o
        for o in scene.objects
        if o.type not in ("CAMERA", "LIGHT") and not o.hide_render
    ]
    if structure.unit != "angstrom" or scene.get("angstrom_per_unit") != 1.0:
        raise ValueError("Scale mismatch: keep one angstrom per scene unit")
    halos = Counter()
    protein = []
    backbone = []
    ligands = []
    bonds = []
    atom_positions = {a.serial: Vector(a.xyz) for a in structure.atoms}
    label_counts = Counter()
    requested_labels = Counter(
        (a.serial, item["text"])
        for item in recipe["annotate"]
        if item["type"] == "callout_label"
        for a in structure.label_residues(item)
        if "resname" not in item or item["resname"] == a.resname
    )
    label_anchors = Counter()
    for (serial, _), count in requested_labels.items():
        label_anchors[serial] += count
    leaders = Counter()
    receivers = [o for o in objects if o.get("role") == "shadow_receiver"]
    if len(receivers) != int(recipe["render"].get("contact_shadow", False)) or any(
        o.type != "MESH" or not o.is_shadow_catcher or len(o.data.polygons) != 1 for o in receivers
    ):
        raise ValueError("The requested contact shadow requires one shadow-only plane.")
    anchors = {a.serial: a.xyz for a in structure.residues.values()}
    xy_min, xy_max = [math.inf, math.inf], [-math.inf, -math.inf]
    camera = scene.camera
    view = camera.matrix_world.inverted()
    projection = (
        camera.calc_matrix_camera(
            bpy.context.evaluated_depsgraph_get(),
            x=scene.render.resolution_x,
            y=scene.render.resolution_y,
        )
        @ view
    )
    for obj in objects:
        if obj in receivers:
            continue
        role = obj.get("role")
        if role not in recipe["constraints"]["allowed_objects"]:
            raise ValueError(f"{obj.name}: unapproved molecular role {role!r}")
        if obj.type != "MESH" and not (role == "callout" and obj.type == "FONT"):
            raise ValueError(f"{obj.name}: unexpected Blender object type for {role}")
        ids = json.loads(obj.get("atom_ids", "[]"))
        if role == "surface" and not ids:
            raise ValueError("A molecular surface requires source atom IDs")
        if ids:
            source = obj.get("source_geometry", obj.data)
            vertices = source.vertices
            if len(vertices) % len(ids):
                raise ValueError("Sphere mesh differs from source atom list")
            stride = len(vertices) // len(ids)
            for i, serial in enumerate(ids):
                bottom = vertices[i * stride].co
                top = vertices[(i + 1) * stride - 1].co
                center = obj.matrix_world @ ((bottom + top) / 2)
                if (
                    serial not in atom_positions
                    or (center - atom_positions[serial]).length > 1e-3
                ):
                    raise ValueError(f"{obj.name}: misplaced sphere for atom {serial}")
        if role == "halo":
            target = obj.get("target")
            selected = [
                Vector(a.xyz)
                for a in structure.ligand_atoms(target, recipe["represent"].get("ligand_atom"))
            ]
            if not selected or not len(obj.data.vertices):
                raise ValueError("Halo must identify a ligand.")
            center = sum(selected, Vector()) / len(selected)
            actual = sum(
                (obj.matrix_world @ v.co for v in obj.data.vertices), Vector()
            ) / len(obj.data.vertices)
            if (center - actual).length > 1e-3:
                raise ValueError("Halo is displaced from its ligand.")
            halos[target] += 1
        if role == "density":
            if structure.density is None:
                raise ValueError("Expected a source density grid.")
            vertices, faces, _ = structure.density
            if (
                len(obj.data.vertices) != len(vertices)
                or len(obj.data.polygons) != len(faces)
                or any(
                    (obj.matrix_world @ v.co - Vector(xyz)).length > 1e-3
                    for v, xyz in zip(obj.data.vertices, vertices)
                )
            ):
                raise ValueError(
                    "Contour geometry differs from the selected density grid."
                )
        if role == "surface":
            cuts = [entry for entry in recipe["annotate"] if entry["type"] == "cutaway"]
            if bool(cuts) != ("source_geometry" in obj):
                raise ValueError(
                    "Surface geometry must agree with the requested cut plane."
                )
            if cuts:
                direction, offset = structure.section_plane(cuts[0], recipe)
                normal = Vector(direction)
                if any(
                    normal.dot(obj.matrix_world @ v.co) > offset + 1e-3
                    for v in obj.data.vertices
                ):
                    raise ValueError("Surface geometry extends past the cut plane.")
            protein.extend(ids)
        elif role in ("cartoon", "ribbon"):
            ca_ids = json.loads(obj.get("ca_ids", "[]"))
            if not ca_ids or (len(ca_ids) == 1 and ids != ca_ids):
                raise ValueError("A backbone segment requires its source Cα atoms.")
            if len(ca_ids) > 1:
                rings = (len(ca_ids) - 1) * recipe["represent"]["subdiv"] + 1
                if len(obj.data.vertices) != 12 * rings:
                    raise ValueError("Backbone mesh does not match its declared source path.")
            backbone.extend(ca_ids)
            if len(ca_ids) > 1:
                # The center of each symmetric sweep ring is the interpolated CA.
                for i, serial in enumerate(ca_ids):
                    offset = i * recipe["represent"]["subdiv"] * 12
                    center = (
                        sum(
                            (
                                obj.matrix_world @ obj.data.vertices[offset + j].co
                                for j in range(12)
                            ),
                            Vector(),
                        )
                        / 12
                    )
                    if (
                        serial not in anchors
                        or (center - Vector(anchors[serial])).length > 1e-3
                    ):
                        raise ValueError(
                            f"{obj.name}: CA position differs from source atom {serial}"
                        )
        elif role == "ball_stick":
            ligands.extend(ids)
            if bool(ids) == ("bond" in obj):
                raise ValueError("A ball-and-stick mesh must identify either atoms or a bond.")
            if "bond" in obj:
                pair = tuple(obj["bond"])
                vertices = obj.data.vertices
                if len(pair) != 2 or len(vertices) != 20:
                    raise ValueError("Ligand bond has invalid endpoints or geometry.")
                for i, serial in enumerate(pair):
                    ring = [obj.matrix_world @ vertices[i * 10 + j].co for j in range(10)]
                    if serial not in atom_positions or (sum(ring, Vector()) / 10 - atom_positions[serial]).length > 1e-3:
                        raise ValueError("Ligand bond endpoint differs from its source atom.")
                bonds.append(pair)
        elif role == "callout":
            serial = obj.get("residue_atom")
            if serial not in label_anchors:
                raise ValueError(f"{obj.name}: invalid residue anchor")
            if obj.type == "FONT":
                label_counts[serial, obj.data.body] += 1
            if obj.type == "MESH":
                leaders[serial] += 1
                start = (
                    sum(
                        (obj.matrix_world @ v.co for v in obj.data.vertices[:10]),
                        Vector(),
                    )
                    / 10
                )
                if (start - atom_positions[serial]).length > 1e-3:
                    raise ValueError(
                        f"{obj.name}: leader does not start at the requested residue"
                    )
        coords = (
            (v.co for v in obj.data.vertices)
            if obj.type == "MESH"
            else map(Vector, obj.bound_box)
        )
        for coord in coords:
            point = obj.matrix_world @ coord
            if not all(map(math.isfinite, point)):
                raise ValueError(f"{obj.name}: nonfinite vertex")
            clip = projection @ point.to_4d()
            if allow_crop and not camera.data.clip_start < clip.w < camera.data.clip_end:
                cropped = True
                continue
            if clip.w <= 0:
                raise ValueError(f"{obj.name}: behind camera")
            x, y = ((clip[i] / clip.w + 1) / 2 for i in (0, 1))
            if not (
                0 <= x <= 1
                and 0 <= y <= 1
                and camera.data.clip_start < clip.w < camera.data.clip_end
            ):
                if not allow_crop:
                    raise ValueError(f"{obj.name}: clipped by camera; enlarge framing margin")
                cropped = True
            xy_min = [min(xy_min[0], x), min(xy_min[1], y)]
            xy_max = [max(xy_max[0], x), max(xy_max[1], y)]
    if allow_crop and (xy_min[0] > 1 or xy_min[1] > 1 or xy_max[0] < 0 or xy_max[1] < 0):
        raise ValueError("The molecular scene is outside the selected camera frame. Recenter the 3D view.")
    if (
        structure.density is not None
        and len([o for o in objects if o.get("role") == "density"]) != 1
    ):
        raise ValueError("The source map requires one visible contour.")
    if halos != Counter(a["target"] for a in recipe["annotate"] if a["type"] == "halo"):
        raise ValueError("Halo count differs from the recipe.")
    if label_counts != requested_labels or leaders != label_anchors:
        raise ValueError(
            "Callout text and leader counts must match the requested source residues"
        )
    rep = recipe["represent"]
    expected_surface = [a.serial for a in structure.atoms if not a.hetero] if rep["style"] == "surface" else []
    expected_ca = list(anchors) if rep["style"] in ("cartoon", "ribbon") or "inner_cartoon" in rep else []
    if Counter(protein) != Counter(expected_surface) or Counter(backbone) != Counter(expected_ca):
        raise ValueError("Protein coverage differs from selected source atoms")
    target = recipe["represent"]["ligand"]
    if Counter(ligands) != Counter(
        a.serial for a in structure.ligand_atoms(target, rep.get("ligand_atom"))
    ):
        raise ValueError("Ligand coverage differs from selected source atoms")
    ligand_ids = set(ligands)
    if Counter(bonds) != Counter(
        (a, b) for a, b in structure.bonds if a in ligand_ids and b in ligand_ids
    ):
        raise ValueError("Ligand connectivity differs from PDB CONECT records")
    project_checks = {}
    if "project" in rep:
        from molviz.geometry.projects import project_parts
        expected, metrics = project_parts(structure, recipe)
        parts = [o for o in objects if o.get("role") in ("selection_detail", "model_trace", "schematic_lipid", "dna_detail")]
        if Counter(o.get("project_part") for o in parts) != Counter(expected.keys()):
            raise ValueError("Project geometry does not match the selected source or schematic.")
        for obj in parts:
            batch = expected[obj["project_part"]]
            if (obj.get("role") != batch.role or len(obj.data.vertices) != len(batch.verts)
                    or len(obj.data.polygons) != len(batch.faces)
                    or any((obj.matrix_world @ v.co - Vector(p)).length > .002
                           for v,p in zip(obj.data.vertices,batch.verts))):
                raise ValueError(f"{obj.name}: project geometry differs from its reference coordinates.")
        project_checks["project"] = metrics
    if "design" in recipe:
        from molviz.local_studio.composition.build import materials, validate_layers

        project_checks["layers"] = validate_layers(objects, structure, recipe)
        project_checks["materials"] = materials(objects, recipe["design"], verify=True)
    return dict(
        **project_checks,
        residues=len(anchors),
        chains=list(structure.chains),
        ligand_atoms=len(ligands),
        visible_objects=len(objects),
        angstrom_per_unit=1,
        framing_xy=[xy_min, xy_max],
        **({"cropped_by_view": cropped} if allow_crop else {}),
    )
