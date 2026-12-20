"""Run Blender workers with a private filesystem, no network and no model keys."""

import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
from tempfile import TemporaryDirectory

from molviz.paths import PACKAGE, TOOLS

HERE = Path(__file__).resolve().parent
LIMIT = 512 * 1024 * 1024


class BuildError(ValueError):
    """A script or its generated scene needs a change."""


def isolation_tool():
    system = shutil.which("bwrap", path="/usr/bin:/bin")
    private = TOOLS / "bwrap"
    if system:
        return Path(system)
    if private.is_file():
        return private
    raise RuntimeError(
        "AI Studio requires Bubblewrap. Install the Linux bubblewrap package or use the AppImage. "
        "The script was not run."
    )


def command(executable, inputs, output, render=False):
    """Expose only runtime resources and the current job. Only the renderer sees GPU devices."""
    tool = isolation_tool()
    path = shutil.which(executable)
    if not path:
        raise RuntimeError("Choose Blender 5.3 in Workspace settings.")
    binary = Path(path).resolve()
    root = binary.parent
    args = [str(tool), "--unshare-all", "--die-with-parent", "--new-session",
            "--cap-drop", "ALL", "--hostname", "molviz", "--clearenv",
            "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
            "--dir", "/home/studio", "--dir", "/runtime"]
    for name in ("usr/lib/x86_64-linux-gnu", "usr/lib64", "usr/lib/locale",
                 "etc/ld.so.cache", "etc/fonts", "usr/share/fonts", "usr/share/fontconfig",
                 "sys/devices/system/cpu", "sys/devices/system/node"):
        if Path("/", name).exists():
            args.extend(("--ro-bind", "/" + name, "/" + name))
    for name in ("lib", "lib64"):
        args.extend(("--symlink", "usr/" + name, "/" + name))
    args.extend(("--ro-bind", str(binary), "/runtime/blender"))
    # Standard portable Blender directories. Never mount the whole directory
    # containing a user-selected binary (it may be the user's home directory).
    if (root / "5.3").is_dir():
        for name in ("lib", "5.3"):
            if (root / name).is_dir():
                args.extend(("--ro-bind", str(root / name), "/runtime/" + name))
    elif Path("/usr/share/blender/5.3").is_dir():
        args.extend(("--ro-bind", "/usr/share/blender/5.3", "/runtime/5.3"))
    else:
        raise RuntimeError("AI Studio needs a Blender 5.3 installation with its 5.3 resource directory.")
    libpath = ["/runtime/lib"]
    if os.environ.get("MOLVIZ_AI_LIBS"):
        # Set by the packaged launcher to its private, read-only runtime.
        runtime_libs = Path(os.environ["MOLVIZ_AI_LIBS"])
        args.extend(("--ro-bind", str(runtime_libs), "/runtime/extra"))
        libpath.append("/runtime/extra")
    if render:
        if Path("/usr/lib/wsl").is_dir():
            args.extend(("--ro-bind", "/usr/lib/wsl", "/usr/lib/wsl"))
            libpath.append("/usr/lib/wsl/lib")
        for dev in sorted(Path("/dev").glob("nvidia*")) + [Path("/dev/dxg")]:
            if dev.is_char_device():
                args.extend(("--dev-bind", str(dev), str(dev)))
        for name in ("/proc/driver/nvidia", "/sys/bus/pci", "/sys/module/nvidia"):
            if Path(name).exists():
                args.extend(("--ro-bind", name, name))
    for name, value in {
        "HOME": "/home/studio", "TMPDIR": "/tmp", "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1", "OPENBLAS_NUM_THREADS": "1",
        "LD_LIBRARY_PATH": ":".join(libpath), "PATH": "/runtime",
    }.items():
        args.extend(("--setenv", name, value))
    for src, dest in [
        (HERE / "bridge.py", "/bridge.py"), (HERE.parent / "validation/policy.py", "/policy.py"),
        (HERE / "framing.py", "/framing.py"), (HERE / "views.py", "/views.py"),
        (HERE / "primitives.py", "/primitives.py"), (HERE / "parts.py", "/parts.py"),
        (HERE / "cutaway.py", "/cutaway.py"), (HERE / "proximity.py", "/proximity.py"),
        (HERE / "audit.py", "/audit.py"), (HERE / "picking.py", "/picking.py"),
        (HERE / "molecular.py", "/molecular.py"),
        (HERE / "bases.py", "/bases.py"), (HERE / "ribbons.py", "/ribbons.py"), (HERE / "look.py", "/look.py"),
        (PACKAGE / "rendering/devices.py", "/devices.py"), *inputs,
    ]:
        args.extend(("--ro-bind", str(src), dest))
    if not render:
        # Reuse only the numerical surface kernels. The script does not see a source checkout.
        for name in ("__init__.py", "backend.py", "reference.py", "_mesh.abi3.so"):
            kernel = PACKAGE / "geometry" / name
            if kernel.is_file():
                args.extend(("--ro-bind", str(kernel), "/geometry/" + name))
    args += ["--bind", str(output), "/result", "--chdir", "/tmp",
             "--", "/runtime/blender", "--background", "--factory-startup",
             "--offline-mode", "--disable-autoexec", "--threads", "4",
             "--python-exit-code", "1", "--python", "/bridge.py",
             "--", "render" if render else "build"]
    return args


def build_limits(summary):
    """Bound construction independently of the user-controlled overall time budget."""
    units = summary.get("atoms", 0) // 1000 + summary.get("contour_faces", 0) // 100000
    cpu = min(300, 120 + 20 * units)
    return cpu, cpu + 30


def run_worker(args, log, seconds, *, build_cpu=None):
    if seconds <= 0:
        raise TimeoutError("The project time budget expired.")
    env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
    if Path(args[0]) == TOOLS / "bwrap" and os.environ.get("MOLVIZ_AI_LIBS"):
        env["LD_LIBRARY_PATH"] = os.environ["MOLVIZ_AI_LIBS"]
    with log.open("wb") as stream:
        try:
            result = subprocess.run(args, env=env, stdin=subprocess.DEVNULL,
                                    stdout=stream, stderr=subprocess.STDOUT, timeout=seconds)
        except subprocess.TimeoutExpired:
            if build_cpu is not None:
                raise BuildError(f"Scene construction exceeded {seconds:.0f} seconds of wall time. "
                                 "Use add_spheres or add_bonds for batches and simplify mesh detail.") from None
            raise TimeoutError("Blender reached the task time limit.") from None
    with log.open("rb") as stream:
        stream.seek(max(0, log.stat().st_size - 8000))
        tail = stream.read().decode(errors="replace")
    if result.returncode:
        if build_cpu is not None and result.returncode in (-signal.SIGXCPU, 128 + signal.SIGXCPU):
            raise BuildError(f"Scene construction reached {build_cpu} CPU seconds (SIGXCPU). "
                             "Use add_spheres or add_bonds for batches. Avoid bpy.ops in loops.")
        if "bwrap:" in tail or "bwrap " in tail:
            raise RuntimeError(
                "Could not start the isolated Blender worker. Check Bubblewrap, user namespaces "
                "and your Blender installation. No unrestricted fallback is enabled."
            )
        diagnostic = next((line[10:] for line in reversed(tail.splitlines())
                           if line.startswith("AI_ERROR: ")), None)
        if diagnostic:
            # A different program cannot fix a missing GPU. Never spend repair
            # requests on failures in the host's own device selection.
            if diagnostic.startswith("ValueError. Cycles found no usable "):
                raise RuntimeError(diagnostic.removeprefix("ValueError. ")[:470])
            raise BuildError(diagnostic[:470])
        raise RuntimeError(f"Blender stopped before producing a verified scene (status {result.returncode}). "
                           f"Check {log.name}.")


def verify_worker(executable, seconds, device="auto"):
    """Check permissions and the executable before a paid generation request."""
    with TemporaryDirectory(prefix="molviz-worker-") as path:
        folder = Path(path)
        require_gpu = device in ("cuda", "optix")
        args = command(executable, [], folder, render=require_gpu)
        log = folder / "version.log"
        if require_gpu:
            # The probe has no program, molecular input or previous scene.
            run_worker([*args[:-1], "probe", device], log, min(seconds, 30))
            if f"AI_DEVICE: {device.upper()}".encode() not in log.read_bytes():
                raise RuntimeError("Could not verify the requested Cycles device.")
            return
        run_worker([*args[:args.index("--") + 2], "--version"], log, min(seconds, 15))
        if not re.search(rb"(?m)^Blender 5\.3\.", log.read_bytes()):
            raise RuntimeError("AI Studio needs Blender 5.3. Check Workspace settings.")


def checked_file(directory, name, limit=LIMIT):
    path = directory / name
    if (path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1
            or not 0 < path.stat().st_size <= limit):
        raise BuildError(f"Blender did not produce a valid {name}.")
    return path


def execute(executable, data, settings, folder, *, program=None, scene=None,
            render=False, seconds=180):
    """Publish only regular files of known types after the isolated child has exited."""
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".worker-", dir=folder) as temp:
        temp = Path(temp)
        config = temp / "settings.json"
        config.write_text(json.dumps(settings, allow_nan=False))
        inputs = [(data, "/data.json"), (config, "/settings.json")]
        if program is not None:
            inputs.append((program, "/program.py"))
        if scene is not None:
            inputs.append((scene, "/input.blend"))
        out = temp / "result"
        out.mkdir()
        args = command(executable, inputs, out, render)
        phase = "render" if render else "build"
        run_worker(args, folder / (phase + ".log"), seconds,
                   build_cpu=None if render else settings.get("build_cpu", 120))
        result = checked_file(out, "scene.blend")
        with result.open("rb") as handle:
            if not handle.read(12).startswith(b"BLENDER"):
                raise BuildError("Expected an uncompressed Blender project.")
        if render:
            from PIL import Image
            meta = json.loads(checked_file(out, "scene.json", 512 * 1024).read_bytes())
            image = checked_file(out, "render.png", 100 * 1024 * 1024)
            with Image.open(image) as viewed:
                if viewed.format != "PNG" or list(viewed.size) != settings["resolution"]:
                    raise BuildError("Unexpected render dimensions.")
                viewed.thumbnail((224, 224))
                if max(b - a for a, b in viewed.convert("RGB").getextrema()) < 3:
                    raise BuildError("The rendered frame is blank. Check lighting, visibility and camera.")
            for filename in ("scene.json", "render.png"):
                (out / filename).replace(folder / filename)
        result.replace(folder / ("scene.blend" if render else ".constructed.blend"))
        if render:
            return meta


def query_scene(executable, data, scene, settings, *, seconds=90):
    """Inspect a saved scene. No user program, model call or writes to the selected version."""
    from PIL import Image
    from molviz.reference.analysis import clean_png

    mode = "detail" if "border" in settings else "pick"
    with TemporaryDirectory(prefix="molviz-inspect-") as directory:
        temp = Path(directory)
        config = temp / "settings.json"
        config.write_text(json.dumps(settings, allow_nan=False))
        inputs = [(data, "/data.json"), (config, "/settings.json"), (scene, "/input.blend")]
        out = temp / "result"
        out.mkdir()
        args = command(executable, inputs, out, render=mode == "detail")
        run_worker([*args[:-1], mode], temp / "review.log", min(seconds, 90))
        if mode == "pick":
            return json.loads(checked_file(out, "pick.json", 16384).read_bytes())
        x, y, w, h = settings["border"]
        file = checked_file(out, "detail.png", 8 * 1024 * 1024)
        with Image.open(file, formats=("PNG",)) as image:
            if image.size != (w, h):
                raise BuildError("Unexpected detail dimensions.")
            return clean_png(image.convert("RGBA"))
