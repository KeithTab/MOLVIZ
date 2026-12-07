"""Device selection regressions for Blender workers on hosts with and without WSL."""

import platform
import runpy
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from config import ROOT


@pytest.fixture
def worker(monkeypatch):
    prefs = Mock(devices=[])
    addons = {"cycles": SimpleNamespace(preferences=prefs)}
    context = SimpleNamespace(preferences=SimpleNamespace(addons=addons))
    monkeypatch.setitem(sys.modules, "bpy", SimpleNamespace(context=context))
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(platform, "release", lambda: "6.6-microsoft-standard-WSL2")
    select = runpy.run_path(str(ROOT / "render.py"))["cycles_device"]
    return select, SimpleNamespace(cycles=SimpleNamespace()), prefs


def device(kind, name, compatible=True):
    return SimpleNamespace(
        type=kind, name=name, id=name, meets_driver_requirement=compatible, use=True
    )


def test_wsl_auto_selects_only_current_compatible_cuda_devices(worker):
    select, scene, prefs = worker
    gpu = device("CUDA", "RTX 3060")
    incompatible = device("CUDA", "Unsupported driver", False)
    cpu = device("CPU", "CPU")
    stale = device("CUDA", "Disconnected GPU")
    prefs.devices = [gpu, incompatible, cpu, stale]
    prefs.get_devices_for_type.return_value = [gpu, incompatible, cpu]

    assert select(scene, "auto") == ("CUDA", ["RTX 3060"])
    assert scene.cycles.device == "GPU"
    assert [d.use for d in prefs.devices] == [True, False, False, False]
    prefs.get_devices_for_type.assert_called_once_with("CUDA")
    prefs.refresh_devices.assert_not_called()


def test_cpu_and_unavailable_backends(worker):
    select, scene, prefs = worker
    prefs.get_devices_for_type.return_value = []
    assert select(scene, "cpu") == ("CPU", ["CPU"])
    prefs.get_devices_for_type.assert_not_called()
    assert select(scene, "auto") == ("CPU", ["CPU"])
    assert scene.cycles.device == "CPU"
    prefs.get_devices_for_type.assert_called_once_with("CUDA")
    for requested in ("cuda", "optix"):
        prefs.get_devices_for_type.reset_mock()
        with pytest.raises(ValueError, match="no usable " + requested.upper()):
            select(scene, requested)
        prefs.get_devices_for_type.assert_called_once_with(requested.upper())
    prefs.refresh_devices.assert_not_called()


def test_optix_on_request_and_in_native_linux_auto(worker, monkeypatch):
    select, scene, prefs = worker
    prefs.devices = [device("OPTIX", "RTX 3060")]
    prefs.get_devices_for_type.return_value = prefs.devices
    assert select(scene, "optix") == ("OPTIX", ["RTX 3060"])
    prefs.get_devices_for_type.assert_called_once_with("OPTIX")
    monkeypatch.setattr(platform, "release", lambda: "6.6-generic")
    prefs.get_devices_for_type.reset_mock()
    assert select(scene, "auto") == ("OPTIX", ["RTX 3060"])
    prefs.get_devices_for_type.assert_called_once_with("OPTIX")
    prefs.refresh_devices.assert_not_called()
