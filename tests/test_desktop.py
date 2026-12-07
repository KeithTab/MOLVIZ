"""Linux workbench regressions for presets, preferences and job snapshots."""

import json
from pathlib import Path

import pytest

from molviz.cli import ROOT
from molviz.config import Recipe
from molviz.desktop.jobs import prepare
from molviz.desktop.workbench import EMPTY_MODELS, Workbench


def test_project_styles_apply_to_the_current_structure(tmp_path):
    service = Workbench(tmp_path)
    catalog = service.bootstrap()
    pdb = str(ROOT / "assets/1MBO.pdb")
    library = catalog["libraries"]["Luminous Lab"]
    styles = [key for group in library.values() for key in group]
    assert len(styles) == len(set(styles)) == 6
    for key in styles:
        recipe = catalog["recipes"][key]
        state = service.structure(pdb, recipe)
        assert state["path"] == pdb and state["residues"] > 0
        assert state["camera"]["view"]["distance"] > 0


def test_native_recipe_roundtrip(tmp_path):
    service = Workbench(tmp_path)
    recipe = Recipe.load("hero_v1")
    recipe["render"]["samples"] = {"value": 7, "min": 3, "max": 8}
    path = tmp_path / "custom.json"
    service.recipe(recipe=recipe, path=path, save=True)
    assert service.recipe(path=str(path)) == recipe


def test_role_snapshot_and_suite_flags(tmp_path):
    roles = {"planner": {"provider": "deepseek", "model": "planner"}, "critic": None}
    job = prepare(tmp_path, "agent", dict(brief="高亮 1MBO", rounds=2, models=roles))
    arguments = job.record["arguments"]
    assert (
        json.loads(Path(arguments[arguments.index("--model-config") + 1]).read_bytes())
        == roles
    )
    assert "高亮 1MBO" in arguments
    failed = tmp_path / "bad"
    with pytest.raises(ValueError):
        prepare(
            failed,
            "agent",
            dict(brief="test", rounds=1, models={"critic": {"model": ""}}),
        )
    assert list(failed.iterdir()) == []
    for suite in ("briefs_v1", "agent_briefs"):
        job = prepare(tmp_path, "eval", {"suite": suite, "reviews": "ignored"})
        assert job.record["arguments"][:3] == ["eval", "--suite", suite]
        assert "--reviews" not in job.record["arguments"]


def test_legacy_settings_import_and_native_preferences_take_precedence(tmp_path):
    folder = tmp_path / "MOLVIZ"
    folder.mkdir()
    # Match the previous launcher's on-disk quoting, UTF-16 escapes and literal percent.
    (folder / "Studio.conf").write_text(
        r'''[General]
workspace="/tmp/\x7814\x7a76\xd83d\xde00, 100%"
blender=/opt/Molecular Studio/blender
models="{\"planner\": {\"provider\": \"ollama\", \"model\": \"\\u672c\\u5730\"}, \"critic\": null}"
'''
    )
    studio = Workbench(tmp_path)
    assert studio.settings["workspace"] == "/tmp/研究😀, 100%"
    assert studio.settings["blender"] == "/opt/Molecular Studio/blender"
    assert studio.settings["models"]["planner"]["model"] == "本地"
    current = studio.preferences(str(tmp_path), "", EMPTY_MODELS)
    assert Workbench(tmp_path).settings == current
