"""Exercise separate planner and vision protocols with real renders and offline replies."""

import argparse
import base64
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

if not __package__:  # Allow direct use from a checkout.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from molviz.paths import EVALUATION
from molviz.local_studio.planning.loop import main
from molviz.reference.analysis import analyze
from molviz.evaluation.rubric import WEIGHTS


def replay(request, timeout):
    body = json.loads(request.data)
    if request.full_url == "https://api.deepseek.com/chat/completions":
        assert request.get_header("Authorization") == "Bearer planner-fixture"
        assert isinstance(body["messages"][1]["content"], str)
        assert body["thinking"] == {"type": "enabled"} and body["reasoning_effort"] == "high"
        answer = {"recipe_id": "hero_v1", "changes": {}}
        response = {"choices": [{"message": {"content": json.dumps(answer)}}]}
    elif request.full_url == "http://127.0.0.1:1234/v1/chat/completions":
        blocks = body["messages"][1]["content"]
        context = json.loads(blocks[0]["text"])
        assert "templates" not in context and "sha256" not in blocks[0]["text"]
        assert "design.layers" in context["allowed"]
        assert base64.b64decode(blocks[1]["image_url"]["url"].split(",")[1]) == analyze(REFERENCE).thumbnail
        answer = {"changes": {
            "design.key_angle": 12,
            "design.layers": [{
                "kind": "profile", "id": "custom", "material": "reference_finish",
                "selection": {"scope": "protein", "start": 8, "end": 20},
                "section": [[1, 0], [0, 1], [-1, 0], [0, -1]],
                "width": 3.8, "thickness": .9, "start_scale": .6, "end_scale": 1, "twist": -90,
            }],
        }}
        response = {"choices": [{"message": {"content": json.dumps(answer)}}]}
    else:
        assert request.full_url == "https://api.anthropic.com/v1/messages"
        assert request.get_header("X-api-key") == "critic-fixture"
        blocks = body["messages"][0]["content"]
        picture = base64.b64decode(blocks[0]["source"]["data"])
        assert picture.startswith(b"\x89PNG\r\n\x1a\n")
        recipe = json.loads(blocks[1]["text"])["recipe"]
        if "design" in recipe:
            assert "sha256" not in blocks[1]["text"] and "id" not in recipe["data"]
            assert recipe["design"]["layers"][0]["id"] == "custom"
            assert picture != analyze(REFERENCE).thumbnail
            rating = 2 if recipe["design"]["key_angle"] == 12 else 4
            changes = {"design.key_angle": 24}
        else:
            rating = 2 if recipe["stage"]["key_energy"] == 30 else 4
            changes = {"stage.key_energy": 35}
        answer = {
            "dimensions": {
                key: {"score": rating, "reason": "Scripted interface fixture"}
                for key in WEIGHTS
            },
            "changes": changes if rating < 4 else {},
        }
        response = {"content": [{"type": "text", "text": json.dumps(answer)}]}
    return io.BytesIO(json.dumps(response).encode())


REFERENCE = EVALUATION / "golden/figure_chains_v1.png"


def exercise(out, free):
    out.mkdir(parents=True, exist_ok=True)
    batch = Path(tempfile.mkdtemp(prefix="split-", dir=out))
    config = batch / "models.json"
    models = {
        "planner": {"provider": "compatible" if free else "deepseek", "model": "planner-fixture"},
        "critic": {"provider": "anthropic", "model": "vision-fixture"},
    }
    settings = json.loads(json.dumps(models))
    if free:
        settings["planner"]["endpoint"] = "http://127.0.0.1:1234/v1"
    config.write_text(json.dumps(settings))
    argv = [
        "agent",
        "--brief",
        "Studio portrait of 1ORC",
        "--model-config",
        str(config),
        "--out",
        str(batch),
    ]
    if free:
        argv.extend(["--reference", str(REFERENCE), "--send-reference"])
    else:
        argv.extend(["--effort", "high"])
        models["planner"]["reasoning_effort"] = "high"
    with (
        patch("sys.argv", argv),
        patch.dict(
            os.environ,
            {
                "DEEPSEEK_API_KEY": "planner-fixture",
                "ANTHROPIC_API_KEY": "critic-fixture",
            },
        ),
        patch("urllib.request.urlopen", side_effect=replay) as transport,
    ):
        main()
    result = json.loads(next(batch.glob("run-*/run.json")).read_text())
    assert transport.call_count == 3
    assert result["models"] == models
    assert (result["best_round"], result["score"]) == (2, 4)
    if free:
        recipe = json.loads(next(batch.glob("run-*/final/recipe.json")).read_bytes())
        assert recipe["design"]["key_angle"] == 24
        assert recipe["design"]["reference"]["sha256"] == analyze(REFERENCE).profile["sha256"]
    print(
        f"[MOLVIZ] {result['mode']} passed with scripted replies, two real previews and a final export."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path.cwd() / "out/model-contract")
    root = parser.parse_args().out
    for free in (False, True):
        exercise(root, free)
