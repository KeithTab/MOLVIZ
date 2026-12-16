"""Publish a complete output directory with rollback and local-edit protection."""

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
import shutil


@contextmanager
def publication_lock(out):
    lock = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield
    finally:
        os.close(lock)


def publish(stage, out):
    with publication_lock(out):
        _publish_locked(stage, out)


def _publish_locked(stage, out):
    files = sorted(stage.iterdir(), key=lambda p: p.name == "scene.json")
    backup = stage / "previous"
    backup.mkdir()
    published = []
    try:
        previous_manifest = out / "scene.json"
        provenance = out / "provenance.json"
        prior = {}
        if previous_manifest.is_file() and provenance.is_file():
            prior = json.loads(provenance.read_bytes())
        # A user may edit a program or a recipe next to its .blend. Retire only
        # unmodified files owned by the previous export, with the same rollback
        # guarantee as the rendered image.
        for key, name in (("program", "design.py"), ("authored_recipe", "recipe.json")):
            target, new = out / name, stage / name
            if not target.is_file():
                continue
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            if prior.get(key, {}).get("sha256") == digest:
                if not new.exists():
                    os.replace(target, backup / name)
                    published.append(target)
            elif new.exists() and hashlib.sha256(new.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Keeping local edits to {name}. Choose a separate output directory.")
        if previous_manifest.is_file() and not (stage / "render.png").exists():
            old = json.loads(previous_manifest.read_text())
            previous_image = out / "render.png"
            if old.get("image") == "render.png" and previous_image.is_file():
                os.replace(previous_image, backup / previous_image.name)
                published.append(previous_image)
        for file in files:
            target = out / file.name
            if target.exists():
                if not target.is_file():
                    raise ValueError(f"Expected an output file at {target}")
                try:
                    os.link(target, backup / file.name)
                except OSError:
                    shutil.copy2(target, backup / file.name)
            os.replace(file, target)
            published.append(target)
    except BaseException:
        for target in reversed(published):
            old = backup / target.name
            if old.exists():
                os.replace(old, target)
            else:
                target.unlink()
        raise
