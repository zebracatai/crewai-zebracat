from __future__ import annotations

import json

import pytest
from zebracat import AuthenticationError

from crewai_zebracat import (
    ZebracatAnswerQuestionTool,
    ZebracatGenerateVideoTool,
    ZebracatGetVideoTool,
    ZebracatPlanVideoTool,
    zebracat_tools,
)
from fake_api import COMPLETED, FAILED, NEEDS_INPUT, PLAN_READY, FakeAPI, task


def test_plan_sends_a_plan_first_request_and_returns_the_price() -> None:
    api = FakeAPI([task("planning"), PLAN_READY])
    tool = ZebracatPlanVideoTool(client=api.client())

    result = json.loads(tool.run(brief="How bees make honey", seconds=30, aspect="vertical"))

    assert api.calls[0].method == "POST" and api.calls[0].url.path == "/api/v1/public/videos"
    assert api.body(0) == {"brief": "How bees make honey", "auto_generate": False, "options": {"seconds": 30, "aspect": "vertical"}}
    assert result["phase"] == "plan_ready"
    assert result["title"] == "How bees make honey"
    assert result["price"]["credits"] == 120 and result["price"]["usd"] == "2.40"
    assert not any(c.url.path.endswith("/generate") for c in api.calls)


def test_a_question_comes_back_and_the_answer_is_sent() -> None:
    api = FakeAPI([NEEDS_INPUT, PLAN_READY])
    client = api.client()

    asked = json.loads(ZebracatPlanVideoTool(client=client).run(brief="bees"))
    assert asked["question"]["id"] == "q1"

    planned = json.loads(ZebracatAnswerQuestionTool(client=client).run(task_id="t1", question_id="q1", answer="Kids"))
    answer_call = next(c for c in api.calls if c.url.path.endswith("/answer"))
    assert json.loads(answer_call.content) == {"question_id": "q1", "answer": "Kids"}
    assert planned["phase"] == "plan_ready"


def test_generate_waits_for_the_mp4() -> None:
    api = FakeAPI([task("generating"), COMPLETED])
    result = json.loads(ZebracatGenerateVideoTool(client=api.client()).run(task_id="t1"))
    assert api.calls[0].url.path == "/api/v1/public/videos/t1/generate"
    assert result["video_url"] == "https://cdn.test/v.mp4"


def test_a_failed_video_is_returned_with_its_error() -> None:
    api = FakeAPI([FAILED])
    result = json.loads(ZebracatGenerateVideoTool(client=api.client()).run(task_id="t1"))
    assert result["phase"] == "failed"
    assert result["error"]["code"] == "engine"


def test_get_video_reads_once() -> None:
    api = FakeAPI([COMPLETED])
    result = json.loads(ZebracatGetVideoTool(client=api.client()).run(task_id="t1"))
    assert len(api.calls) == 1 and result["phase"] == "completed"


def test_a_bad_key_raises_the_documented_401() -> None:
    api = FakeAPI([])
    with pytest.raises(AuthenticationError):
        ZebracatPlanVideoTool(client=api.client(api_key="sk-wrong")).run(brief="bees")


def test_tools_share_one_client_and_declare_the_key() -> None:
    client = FakeAPI([]).client()
    tools = zebracat_tools(client=client)
    assert [t.name for t in tools] == ["zebracat_plan_video", "zebracat_answer_question", "zebracat_generate_video", "zebracat_get_video"]
    assert all(t.client is client for t in tools)
    assert tools[0].env_vars[0].name == "ZEBRACAT_API_KEY"


def test_the_key_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZEBRACAT_API_KEY", "sk-from-env")
    assert ZebracatGetVideoTool().client.api_key == "sk-from-env"


def test_crewai_sees_the_argument_schema() -> None:
    schema = ZebracatPlanVideoTool(api_key="sk-test").args_schema.model_json_schema()
    assert schema["required"] == ["brief"]
    assert set(schema["properties"]) == {"brief", "seconds", "aspect", "media_type", "language"}
