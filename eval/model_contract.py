"""Exercise separate planner and vision protocols with real renders and offline replies."""

import base64
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent.loop import main
from eval.rubric import WEIGHTS


def replay(request, timeout):
    body = json.loads(request.data)
    if request.full_url == "https://api.deepseek.com/chat/completions":
        assert request.get_header("Authorization") == "Bearer planner-fixture"
        assert isinstance(body["messages"][1]["content"], str)
        answer = {"recipe_id": "hero_v1", "changes": {}}
        response = {"choices": [{"message": {"content": json.dumps(answer)}}]}
    else:
        assert request.full_url == "https://api.anthropic.com/v1/messages"
        assert request.get_header("X-api-key") == "critic-fixture"
        blocks = body["messages"][0]["content"]
        picture = base64.b64decode(blocks[0]["source"]["data"])
        assert picture.startswith(b"\x89PNG\r\n\x1a\n")
        settings = json.loads(blocks[1]["text"])["recipe"]["stage"]
        rating = 2 if settings["key_energy"] == 30 else 4
        answer = {
            "dimensions": {
                key: {"score": rating, "reason": "Scripted interface fixture"}
                for key in WEIGHTS
            },
            "changes": {"stage.key_energy": 35} if rating < 4 else {},
        }
        response = {"content": [{"type": "text", "text": json.dumps(answer)}]}
    return io.BytesIO(json.dumps(response).encode())


if __name__ == "__main__":
    out = ROOT / "out/model-contract"
    out.mkdir(parents=True, exist_ok=True)
    batch = Path(tempfile.mkdtemp(prefix="split-", dir=out))
    config = batch / "models.json"
    models = {
        "planner": {"provider": "deepseek", "model": "planner-fixture"},
        "critic": {"provider": "anthropic", "model": "vision-fixture"},
    }
    config.write_text(json.dumps(models))
    argv = [
        "agent",
        "--brief",
        "Studio portrait of 1ORC",
        "--model-config",
        str(config),
        "--out",
        str(batch),
    ]
    with (
        patch("sys.argv", argv),
        patch.dict(
            os.environ,
            {
                "DEEPSEEK_API_KEY": "planner-fixture",
                "ANTHROPIC_API_KEY": "critic-fixture",
            },
        ),
        patch("agent.provider.urllib.request.urlopen", side_effect=replay) as transport,
    ):
        main()
    result = json.loads(next(batch.glob("run-*/run.json")).read_text())
    assert transport.call_count == 3
    assert result["models"] == models
    assert (result["best_round"], result["score"]) == (2, 4)
    print(
        "[MOLVIZ] Split planner and critic passed with scripted replies, two real previews and a final export."
    )
