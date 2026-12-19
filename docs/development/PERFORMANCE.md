# Packaging and geometry performance

MOLVIZ Studio 1.3.1 has two Linux x86_64 AppImages. Use **Lite** when Blender 5.3 is already available. Choose **Studio** for a single offline executable with its own renderer. [Desktop setup](../guides/DESKTOP.md#standalone-linux-executable)

## File size

| Build | Bytes | MiB | Reduction from 0.12.1 |
|---|---:|---:|---:|
| Studio 0.12.1 | 644,614,272 | 614.75 | — |
| Studio 0.13.0 | 485,738,624 | 463.24 | 24.6% |
| Studio Lite 0.13.0 | 102,520,960 | 97.77 | 84.1% |
| Studio 1.0.0 | 485,804,160 | 463.30 | 24.6% |
| Studio Lite 1.0.0 | 102,582,400 | 97.83 | 84.1% |
| Studio 1.1.0 | 485,816,448 | 463.31 | 24.6% |
| Studio Lite 1.1.0 | 102,602,880 | 97.85 | 84.1% |
| Studio 1.2.0 | 485,816,448 | 463.31 | 24.6% |
| Studio Lite 1.2.0 | 102,594,688 | 97.84 | 84.1% |
| Studio 1.3.0 | 490,813,568 | 468.08 | 23.9% |
| Studio Lite 1.3.0 | 107,042,944 | 102.08 | 83.4% |
| Studio 1.3.1 | 490,870,912 | 468.13 | 23.9% |
| Studio Lite 1.3.1 | 107,096,192 | 102.13 | 83.4% |

Studio added 56 KiB relative to the previous local build. Lite added 52 KiB. The comparison uses the versioned files in the two local archives. Additional reference samples, local projects and validation reports stay outside the executables. [Studio validation](STUDIO_VALIDATION.md).

These are individual executable sizes. Lite's figure excludes an existing Blender installation. Both editions include CPython, the Tauri webview, the native geometry module, 19 presets, local structures, the reference reader and the MRC reader. The CLI and the desktop share these files. Both editions have included the AI Studio Python worker and Bubblewrap since 1.0.0. The 1.1.0 executables grew by 12 KiB for Studio and 20 KiB for Lite compared with 1.0.0. The model service is supplied separately. Archived versions and Blender scenes use space in the user workspace.

The 0.12.1 Blender directory accounted for about 453 MiB under the previous compression settings. The build now stages only runtime files. It excludes static Python libraries, Python build configuration directories, tests, debug symbols, Tk and Pillow components outside the supported reference formats. It keeps the source environments untouched. The integrated Blender preserves the NVIDIA kernels and its color management resources. It omits the HIP device kernels and HIP denoiser, Cython, and the optional Python bindings for USD and MaterialX. Core linked libraries stay in place.

The standalone edition uses Zstandard level 21. In a single-sample CPU preview test with the same staged tree, XZ took 18.65 s and Zstandard took 11.07 s from process start through exit. The old image took 11.20 s. These exploratory timings include Blender loading, rendering and AppImage shutdown on this FUSE setup. Lite uses XZ because Blender runs outside that image. Startup times vary with the operating system, mount support and caches.

## CPU geometry

Measurements used an AMD Ryzen 7 5800H under WSL2, CPython 3.12.10, GCC 11 and the bundled 1MBO inputs. Each value is the median of 15 calls after one warm-up. The previous release was loaded from its source ZIP. Compare the two 0.13.0 time columns to isolate the effect of the C++ module. The speedup column also includes the shared Python and viewport improvements made since 0.12.1.

| Task | 0.12.1 | 0.13.0 Python | 0.13.0 native | Speedup over 0.12.1 |
|---|---:|---:|---:|---:|
| Backbone with 14 sides | 37.918 ms | 30.633 ms | 3.059 ms | 12.40× |
| Parse PDB and prepare viewport mesh | 80.915 ms | 62.966 ms | 26.377 ms | 3.07× |
| Cα Gaussian envelope | 154.269 ms | 151.799 ms | 6.769 ms | 22.79× |
| Load and contour the MRC fixture | 96.804 ms | 94.869 ms | 7.473 ms | 12.95× |

The viewport measurement ends before IPC, WebGL upload or painting. Cycles sampling, GPU time and end-to-end export are outside the CPU benchmark. Each row produced the same SHA-256 fingerprint across all three runs. The benchmark hashes float32 positions and topology, plus the relevant color or viewport attributes. Numerical tests separately check double precision, winding, exact-level corners, axis permutations and byte order.

The MRC kernel reads contiguous native float32 maps directly and stores only the positions of crossing cells. In a separate 256³ float32 sphere test, the initial double-buffering prototype peaked at 239.45 MiB of process memory. The final implementation peaked at 149.71 MiB with the same 99,986 vertices and 199,968 triangles. This comparison is between two C++ implementations. Wider source values and non-contiguous samples can still require conversion.

## Render compatibility

On the test machine, both 0.13.0 editions rendered the bundled `hero_v1` and `density_model_v1` previews with Cycles CUDA on an RTX 3060 Laptop GPU. The camera matrix, lights, recipe, bounds, density metadata and scene checks matched 0.12.1. The largest difference in the four PNG comparisons was one code value per 8-bit channel. The recorded Cycles render times ranged from 1.43 to 1.57 seconds in those four 0.13.0 runs. The CPU timing ratios above apply only to mesh preparation.

WSLg exposed OpenGL 4.2 on this machine. Both editions completed EEVEE previews and opened the saved Blender scene with the original camera using Mesa llvmpipe OpenGL 4.5. This software fallback applies to those Blender processes only. [WSLg graphics settings](../guides/CLI.md#renderer-and-hardware)

## Reproduce the checks

Run from a configured checkout. `setup.sh` builds the optional C++17 module when a compiler is available. Use `CXX` to choose a compiler. A normal Python wheel runs the portable implementation. Both AppImages ship a shared stable-ABI extension for the host and Blender, with no compiler required on the destination system.

```bash
.conda/molviz/bin/python packaging/build_native.py
MOLVIZ_GEOMETRY=python .conda/molviz/bin/python -m molviz.evaluation.bench_geometry --repeat 15
MOLVIZ_GEOMETRY=native .conda/molviz/bin/python -m molviz.evaluation.bench_geometry --repeat 15
```

The default `auto` selects the native module when it can be imported. `native` makes a missing extension an error for certification runs. `python` forces the portable path. `--runtime-info` reports the host selection. The `geometry_backend` value in `provenance.json` records the implementation used in the render process. The exported `design.py` remains a standalone Python program for the matching Blender scene.

After [building both editions](../guides/DESKTOP.md#verify-or-build), run the following from the checkout root. For a downloaded build, set `studio` to the path of the versioned AppImage.

```bash
studio=./dist/current/MOLVIZ-Studio.AppImage
work=$(mktemp -d)
"$studio" --runtime-info
"$studio" --verify-desktop "$work/desktop"
"$studio" --cli eval --suite briefs_v1 --out "$work/presets.json"
"$studio" --cli eval --suite composition_v2 --out "$work/composition.json"
```

Use the same commands with `./dist/current/MOLVIZ-Studio-Lite.AppImage` and a local Blender 5.3 installation. [Build instructions](../guides/DESKTOP.md#verify-or-build)
