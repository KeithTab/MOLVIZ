"""Cycles device selection for the isolated Blender worker."""

import platform
import sys


def is_wsl():
    return sys.platform == "linux" and "microsoft" in platform.release().lower()


def cycles_device(scene, requested):
    """Probe only requested Cycles backends and enable their current usable devices."""
    import bpy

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
