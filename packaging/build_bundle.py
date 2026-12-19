"""Create a portable source distribution from code, build inputs and published guides."""

from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib
import zipfile

from releases import publish

ROOT = Path(__file__).resolve().parents[1]


def sources():
    # The Python wheel and the source archive use the same runtime resource list.
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf8"))
    data = config["tool"]["setuptools"]["package-data"]["molviz"]
    patterns = (
        "pyproject.toml", "README.md", "CHANGELOG.md", "setup.sh", "MOLVIZ-Studio.sh", "cli.py",
        "src/molviz/**/*.py", "src/molviz/geometry/cpp/*.cpp", "src/molviz/geometry/cpp/*.hpp",
        *(f"src/molviz/{pattern}" for pattern in data),
        "frontend/package*.json", "frontend/build.mjs", "frontend/index.html",
        "frontend/src/**/*.js", "frontend/src/**/*.jsx", "frontend/src/**/*.css", "frontend/tests/*.js",
        "packaging/*.py", "packaging/appimage/*", "packaging/locks/*.lock",
        "tests/**/test_*.py",
        "docs/README.md", "docs/guides/*.md", "docs/guides/*.pdf",
        "docs/architecture/*.md", "docs/development/PERFORMANCE.md", "docs/development/STUDIO_VALIDATION.md",
        "docs/images/*.png", "docs/tutorials/*.md",
        "research/*/*.py", "research/*/*.md", "research/*/*.json",
    )
    return sorted({
        p for pattern in patterns for p in ROOT.glob(pattern)
        if p.is_file() and not p.is_symlink() and not p.name.startswith(".")
    })


def build():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf8"))["project"]["version"]
    product = f"MOLVIZ-Studio-{version}"
    release = ROOT / "dist"
    release.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=release) as scratch:
        dest = Path(scratch) / f"{product}-linux-x86_64.zip"
        with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sources():
                archive.write(path, str(Path(product) / path.relative_to(ROOT)))
        publish(release, version, [dest])
        print(release / "archive" / f"v{version}" / dest.name)


if __name__ == "__main__":
    build()
