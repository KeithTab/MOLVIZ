"""Blender 5.3 runtime boundary and artifact export."""

import hashlib
import os
import platform
import sys
import traceback
import json
import time
import bpy


def is_wsl():
    return sys.platform == "linux" and "microsoft" in platform.release().lower()


def cycles_device(scene, requested):
    """Probe only requested Cycles backends and enable their current usable devices."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    if requested == "auto":
        candidates = ["CUDA"] if is_wsl() else ["OPTIX", "CUDA"]
    else:
        candidates = [] if requested == "cpu" else [requested.upper()]
    for backend in candidates:
        try:
            prefs.compute_device_type = backend
        except TypeError:
            continue
        devices = [
            d
            for d in prefs.get_devices_for_type(backend)
            if d.type == backend and d.meets_driver_requirement
        ]
        if devices:
            selected = {d.id for d in devices}
            for device in prefs.devices:
                device.use = device.type == backend and device.id in selected
            scene.cycles.device = "GPU"
            return backend, sorted(d.name for d in devices)
    if requested not in ("cpu", "auto"):
        hint = (
            "Select CUDA in Studio or use --device cuda."
            if requested == "optix"
            else "Check NVIDIA driver and device access with nvidia-smi."
        )
        raise ValueError(f"Cycles found no usable {requested.upper()} device. {hint}")
    scene.cycles.device = "CPU"
    return "CPU", ["CPU"]


def configure(recipe):
    if bpy.app.version[:2] != (5, 3):
        raise ValueError(
            f"Blender 5.3 is required (found {bpy.app.version_string}). "
            "Choose it in Workspace settings or set MOLVIZ_BLENDER."
        )
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene["angstrom_per_unit"] = 1.0
    spec = recipe["render"]
    if spec["engine"] == "eevee":
        if spec.get("device", "auto") != "auto":
            raise ValueError(
                "EEVEE selects its graphics device through Blender. Use --device auto."
            )
        scene.render.engine = "BLENDER_EEVEE"
        scene.eevee.taa_render_samples = spec["samples"]
        scene["backend"] = "EEVEE"
    else:
        scene.render.engine = "CYCLES"
        scene.cycles.samples = spec["samples"]
        scene.cycles.seed = recipe["meta"]["seed"]
        scene.cycles.use_denoising = True
        requested = spec.get("device", "auto")
        backend, names = cycles_device(scene, requested)
        scene["backend"] = backend
        scene["render_devices"] = names
        detail = " (no usable GPU found)" if requested == "auto" else ""
        if backend != "CPU":
            detail = f" ({', '.join(names)})"
        print(f"[MOLVIZ] Cycles device: {backend}{detail}", flush=True)
    if "bloom" in spec:
        # A WSL background Cycles job can compute on CUDA without a graphics context.
        if scene.render.engine == "CYCLES" and is_wsl():
            scene.render.compositor_device = "CPU"
        tree = bpy.data.node_groups.new("Highlight bloom", "CompositorNodeTree")
        tree.interface.new_socket(
            name="Image", in_out="OUTPUT", socket_type="NodeSocketColor"
        )
        source = tree.nodes.new("CompositorNodeRLayers")
        glare = tree.nodes.new("CompositorNodeGlare")
        glare.inputs["Type"].default_value = "Bloom"
        glare.inputs["Threshold"].default_value = spec["bloom"]["threshold"]
        glare.inputs["Strength"].default_value = spec["bloom"]["strength"]
        output = tree.nodes.new("NodeGroupOutput")
        tree.links.new(source.outputs["Image"], glare.inputs["Image"])
        tree.links.new(glare.outputs["Image"], output.inputs["Image"])
        scene.compositing_node_group = tree
    scene.render.resolution_x, scene.render.resolution_y = spec["resolution"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = spec.get("transparent", False)
    scene.render.image_settings.color_mode = "RGBA" if scene.render.film_transparent else "RGB"
    if "outline_px" in spec:
        scene.render.use_freestyle = True
        lines = bpy.context.view_layer.freestyle_settings.linesets[0]
        lines.linestyle = bpy.data.linestyles.new("Outer contour")
        lines.select_silhouette = lines.select_border = lines.select_crease = False
        lines.select_external_contour = True
        lines.linestyle.thickness = spec["outline_px"]
        lines.linestyle.color = (0.018, 0.025, 0.035)
    scene.view_settings.view_transform = spec["view_transform"]
    bpy.context.preferences.filepaths.save_version = 0


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf8")


def export(out, recipe, path, structure, checks, preview, adaptations=(), authored=None):
    from geometry import backend_name

    scene = bpy.context.scene
    image = "preview.png" if preview else "render.png"
    scene.render.filepath = "//" + image
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    extra = {}
    if "design" in recipe:
        from composition.program import export_program

        dump(out / "recipe.json", authored or recipe)
        extra["authored_recipe"] = dict(
            filename="recipe.json", sha256=hashlib.sha256((out / "recipe.json").read_bytes()).hexdigest()
        )
        extra["program"] = export_program(out, scene, recipe, checks["materials"], digest)
        if reference := recipe["design"].get("reference"):
            extra["reference"] = reference
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "scene.blend"))
    start = time.monotonic()
    bpy.ops.render.render(write_still=True)
    elapsed = time.monotonic() - start
    if not (out / image).is_file():
        raise RuntimeError("PNG export failed; check output permissions")
    if not preview:
        thumbnail = bpy.data.images.load(str(out / image))
        w, h = thumbnail.size
        ratio = min(640 / w, 360 / h, 1)
        thumbnail.scale(max(1, round(w * ratio)), max(1, round(h * ratio)))
        thumbnail.filepath_raw = str(out / "preview.png")
        thumbnail.file_format = "PNG"
        thumbnail.save()
        bpy.data.images.remove(thumbnail)
    provenance = dict(
        recipe["provenance"],
        input_file=path.name,
        input_sha256=digest,
        blender=bpy.app.version_string,
        geometry_backend=backend_name(),
        build=bpy.app.build_hash.decode(),
        recipe=recipe["id"],
        output_license="Unspecified by project owner",
        **extra,
    )
    dump(out / "provenance.json", provenance)
    dump(
        out / "scene.json",
        dict(
            recipe=recipe,
            adaptations=list(adaptations),
            checks=checks,
            density=structure.density[2] if structure.density else None,
            center=structure.center,
            bbox=structure.bbox,
            image=image,
            render_seconds=elapsed,
            engine=scene.render.engine,
            backend=scene["backend"],
            devices=list(scene.get("render_devices", [])),
            camera_matrix=[list(row) for row in scene.camera.matrix_world],
            lights={
                o.name: dict(
                    energy=o.data.energy,
                    size=o.data.size if o.data.type == "AREA" else o.data.shadow_soft_size,
                    position=list(o.location),
                )
                for o in scene.objects
                if o.type == "LIGHT"
            },
        ),
    )


def run_background(action):
    """Finish a dedicated worker after files close, including on WSL audio teardown failures."""
    status = 0
    try:
        action()
    except SystemExit as error:
        status = error.code if isinstance(error.code, int) else 1
    except Exception:
        traceback.print_exc()
        status = 1
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(status)
