"""Compatibility launcher for older Python and Blender command lines."""

if __name__ == "__main__":
    from pathlib import Path
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    from molviz.cli import entrypoint

    entrypoint()
