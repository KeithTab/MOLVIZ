"""Create the extract-and-run project distribution for Linux x64."""

from pathlib import Path
import tomllib
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def sources():
    patterns = (
        "*.py",
        "pyproject.toml",
        "README.md",
        "CHANGELOG.md",
        "packaging/locks/*.lock",
        "setup.sh",
        "MOLVIZ-Studio.sh",
        "geometry/*.py",
        "geometry/cpp/*.cpp",
        "geometry/cpp/*.hpp",
        "composition/*.py",
        "agent/*.py",
        "agent/*.json",
        "desktop/*.py",
        "desktop/tauri.conf.json",
        "desktop/capabilities/*.json",
        "desktop/web/*",
        "desktop/web/fonts/*",
        "studio/package*.json",
        "studio/build.mjs",
        "studio/index.html",
        "studio/src/*",
        "studio/tests/*.js",
        "packaging/*.py",
        "mining/*.py",
        "assets/*.*",
        "recipes/*.json",
        "eval/*.py",
        "tests/test_*.py",
        "eval/tauri_smoke.js",
        "eval/*.json",
        "eval/*.md",
        "eval/golden/*.png",
        "docs/CLI.md",
        "docs/COMPOSITION.md",
        "docs/DESIGN.md",
        "docs/DESKTOP.md",
        "docs/PERFORMANCE.md",
        "docs/*.png",
        "docs/tutorials/*.md",
        "research/*/*.py",
        "research/*/*.md",
        "research/*/*.json",
        "packaging/appimage/*",
    )
    return sorted(
        {p for pattern in patterns for p in ROOT.glob(pattern) if p.is_file()}
    )


def build():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf8"))[
        "project"
    ]["version"]
    product = "MOLVIZ-Studio-" + version
    dest = ROOT / "dist" / (product + "-linux-x86_64.zip")
    dest.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sources():
            archive.write(path, str(Path(product) / path.relative_to(ROOT)))
    print(dest)


if __name__ == "__main__":
    build()
