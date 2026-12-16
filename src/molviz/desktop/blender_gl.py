"""Choose the WSLg OpenGL context for Blender's editor and EEVEE only."""

import os
from pathlib import Path
import subprocess
import sys


def _create_context():
    """Ask EGL for an OpenGL 4.3 core context inside a disposable process."""
    from ctypes import CDLL, POINTER, byref, c_int, c_uint, c_void_p

    egl = CDLL("libEGL.so.1")

    def function(name, result, *args):
        fn = getattr(egl, name)
        fn.restype, fn.argtypes = result, args
        return fn

    handle, ints = c_void_p, POINTER(c_int)
    display = function("eglGetDisplay", handle, handle)(None)
    if not display or not function("eglInitialize", c_uint, handle, ints, ints)(display, None, None):
        return False
    if not function("eglBindAPI", c_uint, c_uint)(0x30A2):  # EGL_OPENGL_API
        return False
    # EGL_RENDERABLE_TYPE = OPENGL_BIT, SURFACE_TYPE = PBUFFER_BIT, RED_SIZE = 8.
    attrs = (c_int * 7)(0x3040, 8, 0x3033, 1, 0x3024, 8, 0x3038)
    config, count = handle(), c_int()
    choose = function("eglChooseConfig", c_uint, handle, ints, POINTER(handle), c_int, ints)
    if not choose(display, attrs, byref(config), 1, byref(count)) or not count.value:
        return False
    # EGL_CONTEXT_MAJOR_VERSION, MINOR_VERSION, OPENGL_PROFILE_MASK, EGL_NONE.
    request = (c_int * 7)(0x3098, 4, 0x30FB, 3, 0x30FD, 1, 0x3038)
    create = function("eglCreateContext", handle, handle, handle, handle, ints)
    return bool(create(display, config, None, request))


def _supported(env):
    # Probe outside Tauri so driver initialization cannot change its live WebGL context.
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(Path(__file__).resolve())], env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def graphics_command(command, env):
    """Keep the host environment intact and preserve explicit driver choices."""
    if "microsoft" not in os.uname().release.lower() or not env.get("DISPLAY"):
        return command, env
    setting = env.get("LIBGL_ALWAYS_SOFTWARE")
    if setting is None:
        if _supported(env):
            return command, env
    elif setting.lower() not in {"1", "true", "yes", "on"}:
        return command, env
    # WSLg's software Wayland context can lose its connection on window close.
    fallback = dict(env, LIBGL_ALWAYS_SOFTWARE="1", WAYLAND_DISPLAY="", XDG_SESSION_TYPE="x11")
    if not _supported(fallback):
        return command, env
    print("[MOLVIZ] Using Mesa software OpenGL for this Blender graphics context.", flush=True)
    return [command[0], "--gpu-backend", "opengl", *command[1:]], fallback


if __name__ == "__main__":
    raise SystemExit(0 if _create_context() else 1)
