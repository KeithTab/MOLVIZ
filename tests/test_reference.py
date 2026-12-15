"""Composition, reference privacy and feedback behavior on the host."""

from io import BytesIO
import json
import sys
from unittest.mock import patch

import pytest

from agent.compose import compose
from agent.loop import main, run_agent
from agent.planner import list_recipes
from agent.reference import analyze, difference
from composition.contract import blank_recipe
from config import Recipe, ROOT
from molviz.desktop.jobs import prepare
from molviz.desktop.workbench import EMPTY_MODELS, Workbench

REFERENCE = ROOT / "eval/golden/figure_chains_v1.png"
OTHER = ROOT / "eval/golden/hero_v1.png"


def test_reference_measurements_and_graph_do_not_require_recipes(tmp_path):
    ref = analyze(REFERENCE)
    assert ref.profile == analyze(REFERENCE).profile
    assert ref.thumbnail.startswith(b"\x89PNG")
    assert 2 <= len(ref.profile["palette"]) <= 5
    assert difference(ref.profile, ref.profile) == 0
    assert difference(ref.profile, analyze(OTHER).profile) > .01
    with patch.object(Recipe, "load", side_effect=AssertionError("No preset lookup")):
        r = compose("按链配色，半透明包络和配体距离", reference=ref)
    assert r["meta"]["version"] == 2
    assert r["design"]["reference"]["sha256"] == ref.profile["sha256"]
    assert [v["kind"] for v in r["design"]["layers"]] == ["envelope", "distances"]
    assert r["represent"]["color"]["scheme"] == "chain"
    assert r["represent"]["ligand"] == "*"
    assert str(REFERENCE) not in json.dumps(r)
    path = tmp_path / "recipe.json"
    r.save(path)
    assert Recipe.load(path) == r


def test_optional_model_gets_only_approved_thumbnail_and_validated_changes():
    ref = analyze(REFERENCE)
    class Planner:
        def ask(self, instructions, context, image=None):
            self.image = image
            assert "sha256" not in json.dumps(context)
            assert "templates" not in context
            return {"changes": {"design.key_angle": 34, "design.layers": [
                dict(id="tube", material="reference_finish", kind="trace", radius=.8,
                     selection=dict(scope="protein", chain="A"))]}}
    planner = Planner()
    r = compose(reference=ref, provider=planner)
    assert planner.image is None
    assert r["design"]["layers"][0]["id"] == "tube"
    assert "molecular_layer" in r["constraints"]["allowed_objects"]
    assert r["design"]["key_angle"] == 34
    compose(reference=ref, provider=planner, send_reference=True)
    assert planner.image is ref
    with pytest.raises(ValueError):
        compose(reference=ref, send_reference=True)
    for unsafe in [{"code": "import bpy"}, {"changes": {"data.id": "ALTR"}},
                   {"changes": {"design.layers": [{"python": "bad"}]}},
                   {"changes": {"design.materials": []}}]:
        with patch.object(planner, "ask", return_value=unsafe), pytest.raises(ValueError):
            compose(reference=ref, provider=planner)


def test_restyle_strength_and_manual_view(tmp_path):
    base = Recipe.load("pocket_cpk_v1")
    view = dict(distance=110, up=[0, 0, 1], target=[1, 2, 3])
    base["camera"]["view"] = view.copy()
    ref = analyze(OTHER)
    r = compose(base=base, reference=ref, strength=.35)
    assert r["camera"]["view"] == view
    assert r["design"]["reference"]["strength"] == .35
    assert r != compose(base=base, reference=ref)
    with pytest.raises(ValueError):
        compose(reference=ref, strength=0)
    invalid = tmp_path / "bad.png"
    invalid.write_bytes(b"not an image")
    with pytest.raises(ValueError):
        analyze(invalid)


def test_all_original_presets_accept_a_local_reference_without_changing_pose():
    reference = analyze(REFERENCE)
    for base in list_recipes().values():
        result = compose(base=base, reference=reference)
        assert "design" not in base
        assert result["data"] == base["data"] and result["camera"] == base["camera"]
        assert result["annotate"] == base["annotate"]
        assert result["design"]["bindings"]["subject"] == "reference_finish"
        assert result["provenance"]["verified"] is None


def test_workbench_rejects_stale_reference_and_shows_overlay(tmp_path):
    service = Workbench(tmp_path)
    original = Recipe.load("hero_v1")
    assert service.recipe(recipe=original, migrate=True)["meta"]["version"] == 2
    source = str(ROOT / "assets/1MBO.pdb")
    state = service.structure(source, original)
    analysis = service.reference(REFERENCE)
    assert analysis["image"].startswith("data:image/png;base64,")
    with pytest.raises(ValueError, match="changed"):
        service.compose(original, reference=OTHER, fingerprint=analysis["profile"]["sha256"])
    r = service.compose(original, "trace residues 4-20", reference=REFERENCE,
                        version=state["version"], fingerprint=analysis["profile"]["sha256"])
    guide = service.structure(source, r)
    assert len(guide["overlays"]) == 1
    assert guide["style"]["top"] == r["stage"]["background_top"]
    assert guide["mesh"]["colors"] != state["mesh"]["colors"]
    assert guide["version"] == state["version"]
    job = prepare(tmp_path, "agent", dict(brief="", rounds=2, reference=REFERENCE,
                                          models=EMPTY_MODELS, input=source))
    args = job.record["arguments"]
    assert "--compose" in args and "--send-reference" not in args
    assert args[args.index("--reference-sha256") + 1] == analysis["profile"]["sha256"]


def test_local_feedback_chooses_closest_appearance_without_claiming_a_rating(tmp_path):
    pictures = iter([OTHER, ROOT / "eval/golden/figure_secondary_v1.png", OTHER])
    def render(r, path, folder, preview):
        r.save(folder / "recipe.json")
        if preview:
            (folder / "preview.png").write_bytes(next(pictures).read_bytes())
        return {"checks": {"residues": 153}}

    with patch("agent.loop.list_recipes", side_effect=AssertionError("No retrieval")), patch(
        "agent.loop.compile_image", side_effect=render
    ):
        work = run_agent("", "1MBO", tmp_path, 3, reference=REFERENCE)
    run = json.loads((work / "run.json").read_bytes())
    assert run["score"] is None and run["mode"] == "composition"
    events = [json.loads(row) for row in (work / "events.jsonl").read_text().splitlines()]
    distances = [e["distance"] for e in events if e["tool"] == "reference_distance"]
    assert len(distances) == 3
    assert run["reference_distance"] == min(distances)
    assert run["best_round"] == distances.index(min(distances)) + 1
    assert Recipe.load(work / "final/recipe.json") == Recipe.load(
        work / f"round-{run['best_round']}/recipe.json")


def test_free_volume_and_ligand_free_compose():
    data = dict(source="map", id="myoglobin_model.mrc")
    v = compose("add an envelope", reference=analyze(REFERENCE), data=data)
    assert v["represent"]["style"] == "density" and not v["design"]["layers"]
    assert compose("glossy teal")["design"]["bindings"]["subject"] == "brief_finish"
    assert Recipe(blank_recipe(data))["data"]["stride"] == 1


def test_reference_thumbnail_strips_metadata_and_rejects_blank_alpha(tmp_path):
    from PIL import Image, PngImagePlugin

    source = tmp_path / "metadata.png"
    info = PngImagePlugin.PngInfo()
    info.add_text("Comment", "private-file-marker")
    Image.new("RGBA", (900, 220), (3, 15, 40, 255)).save(source, pnginfo=info)
    ref = analyze(source)
    assert b"private-file-marker" in source.read_bytes()
    assert b"private-file-marker" not in ref.read_bytes()
    with Image.open(BytesIO(ref.read_bytes())) as thumb:
        assert max(thumb.size) == 768
    Image.new("RGBA", (40, 40), (0, 0, 0, 0)).save(source)
    with pytest.raises(ValueError, match="transparent"):
        analyze(source)


def test_free_cli_requires_explicit_model_choice_even_when_a_default_exists():
    args = ["agent", "--reference", str(REFERENCE), "--pdb", "1MBO"]
    with patch.dict("os.environ", MOLVIZ_MODEL="implicit-service"), patch(
        "agent.loop.run_agent",
    ) as run, patch.object(sys, "argv", args):
        main()
        assert run.call_args.args[4] is None
        assert run.call_args.kwargs["critic_provider"] is None
        args.extend(["--model", "chosen-service"])
        main()
        assert run.call_args.args[4].model == "chosen-service"
