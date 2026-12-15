"""Keep WSLg editor workarounds local to Blender graphics processes."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import cli
from desktop import blender_gl


def platform(monkeypatch, version="6.6-microsoft-standard-WSL2"):
    monkeypatch.setattr(blender_gl, "os", SimpleNamespace(uname=lambda: SimpleNamespace(release=version)))


@pytest.mark.parametrize("release,env", [
    ("6.8-linux", {"DISPLAY": ":0"}),
    ("6.8-microsoft", {"WAYLAND_DISPLAY": "wayland-0"}),
    ("6.8-microsoft", {"DISPLAY": ":0", "LIBGL_ALWAYS_SOFTWARE": "0"}),
])
def test_unrelated_sessions_never_launch_a_probe(monkeypatch, release, env):
    platform(monkeypatch, release)
    probe = Mock()
    monkeypatch.setattr(blender_gl, "_supported", probe)
    assert blender_gl.graphics_command(["blender"], env) == (["blender"], env)
    probe.assert_not_called()


@pytest.mark.parametrize("verdicts", [[True], [False, False]])
def test_dont_switch_drivers_without_a_verified_alternative(monkeypatch, verdicts):
    platform(monkeypatch)
    monkeypatch.setattr(blender_gl, "_supported", Mock(side_effect=verdicts))
    env = {"DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-0"}
    args = ["blender", "scene.blend"]
    assert blender_gl.graphics_command(args, env) == (args, env)


def test_wslg_fallback_is_private_to_the_child(monkeypatch):
    platform(monkeypatch)
    probe = Mock(side_effect=[False, True])
    monkeypatch.setattr(blender_gl, "_supported", probe)
    original = {"DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-0", "MOLVIZ_BLENDER": "blender"}
    args = ["blender", "-b", "--factory-startup"]
    command, env = blender_gl.graphics_command(args, original)
    assert command == ["blender", "--gpu-backend", "opengl", *args[1:]]
    assert env == dict(original, WAYLAND_DISPLAY="", LIBGL_ALWAYS_SOFTWARE="1", XDG_SESSION_TYPE="x11")
    assert "LIBGL_ALWAYS_SOFTWARE" not in original and original["WAYLAND_DISPLAY"] == "wayland-0"


@pytest.mark.parametrize("engine", ["cycles", "eevee"])
def test_only_eevee_requests_opengl_on_the_render_path(monkeypatch, tmp_path, engine):
    recipe = cli.Recipe.load("hero_v1")
    recipe["render"]["engine"] = engine
    path = tmp_path / "input.json"
    recipe.save(path)
    check = Mock(side_effect=lambda args, env: (args, env))
    monkeypatch.setattr(blender_gl, "graphics_command", check)
    command = Mock()
    monkeypatch.setattr(cli.subprocess, "run", command)
    cli.main(["render", "--recipe", str(path), "--preview", "--out", str(tmp_path / "render")])
    command.assert_called_once()
    assert check.call_count == int(engine == "eevee")
