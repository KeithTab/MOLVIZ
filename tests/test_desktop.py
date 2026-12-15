"""Linux workbench regressions for presets, preferences and job snapshots."""

import json
from hashlib import sha256
from pathlib import Path

import pytest

from molviz.cli import ROOT
from molviz.config import Recipe
from molviz.desktop.jobs import prepare
from molviz.desktop.workbench import EMPTY_MODELS, Workbench, original_input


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


def test_recipe_history_resolves_only_the_verified_local_input(tmp_path):
    source = tmp_path / "user-input.cif"
    source.write_bytes(b"selected structure")
    provenance = dict(input_file=source.name, input_sha256=sha256(source.read_bytes()).hexdigest())
    record = dict(arguments=["render", "--pdb", str(source)])
    cache = tmp_path / "cache"
    assert original_input(record, provenance, cache) == str(source)
    source.write_bytes(b"other structure")
    assert original_input(record, provenance, cache) is None
    cache.mkdir()
    (cache / source.name).write_bytes(b"selected structure")
    assert original_input(record, provenance, cache) == str(cache / source.name)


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
    for suite in ("briefs_v1", "composition_v2", "agent_briefs"):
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


def test_private_model_keys_survive_restart_and_stay_bound_to_their_role_and_service(tmp_path):
    service = Workbench(tmp_path)
    roles = {
        "planner": {"provider": "openai", "model": "text", "api_key": " fixture-first "},
        "critic": {"model": "vision", "api_key": "fixture-second"},
    }
    def save(models):
        return service.preferences(str(tmp_path / "jobs"), "", models)["models"]

    public = save(roles)
    assert all(spec["has_api_key"] for spec in public.values())
    assert "fixture-" not in json.dumps(public)
    assert service.settings_file.stat().st_mode & 0o777 == 0o600
    service = Workbench(tmp_path)
    assert service.bootstrap()["settings"]["models"] == public
    public["planner"]["model"] = "different-model"
    public["critic"]["api_key"] = "replacement"
    public = save(public)
    assert service._model_keys == {"planner": "fixture-first", "critic": "replacement"}
    public["planner"]["endpoint"] = "https://example.invalid/v1"
    del public["critic"]["has_api_key"]
    assert not any(spec.get("has_api_key") for spec in save(public).values())
    assert Workbench(tmp_path)._model_keys == {}


def test_invalid_direct_key_preserves_previous_settings(tmp_path):
    service = Workbench(tmp_path)
    service.preferences(str(tmp_path), "", {"planner": {"model": "text", "api_key": "original"}})
    with pytest.raises(ValueError, match="without spaces"):
        service.preferences(str(tmp_path), "", {"planner": {"model": "text", "api_key": "one\ntwo"}})
    assert Workbench(tmp_path)._model_keys == {"planner": "original"}
