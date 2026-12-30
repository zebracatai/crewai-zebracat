"""Every way in, checked by what reaches the API: the header each request carries."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict, List

import httpx
import pytest
from pydantic import ValidationError
from zebracat import ZebracatError

from crewai_zebracat import ZebracatGetVideoTool, ZebracatPlanVideoTool, zebracat_tools
from fake_api import BASE, COMPLETED

KEY = "sk-passed-in-code"
TOKEN = "zoa_passed-in-code"


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> List[httpx.Headers]:
    """The headers of each request of clients the tools make themselves, with no key set and an empty home folder."""
    seen: List[httpx.Headers] = []

    def answer(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.test"
        seen.append(request.headers)
        return httpx.Response(200, json=COMPLETED)

    real_client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **options: real_client(transport=httpx.MockTransport(answer), **options))
    monkeypatch.setenv("ZEBRACAT_BASE_URL", BASE)
    monkeypatch.delenv("ZEBRACAT_API_KEY", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    return seen


@pytest.fixture
def signed_in(sent: List[httpx.Headers], tmp_path: Path) -> None:
    """What `python -m zebracat login` leaves behind."""
    folder = tmp_path / ".zebracat"
    folder.mkdir(mode=0o700)
    stored = {
        "access_token": "zoa_stored",
        "refresh_token": "zor_stored",
        "client_id": "client",
        "token_endpoint": f"{BASE}/api/oauth/token",
        "base_url": BASE,
        "expires_at": "2099-01-01T00:00:00Z",
    }
    (folder / "credentials.json").write_text(json.dumps(stored))


def one_tool(**ways: Any) -> ZebracatGetVideoTool:
    return ZebracatGetVideoTool(**ways)


def from_the_set(**ways: Any) -> Any:
    return zebracat_tools(**ways)[3]


both = pytest.mark.parametrize("make", [one_tool, from_the_set])
Make = Callable[..., Any]


@both
def test_an_api_key(make: Make, sent: List[httpx.Headers], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZEBRACAT_API_KEY", "sk-from-env")
    make(api_key=KEY).run(task_id="t1")
    assert sent[0]["x-api-key"] == KEY and "authorization" not in sent[0]


@both
def test_the_key_in_the_environment(make: Make, sent: List[httpx.Headers], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZEBRACAT_API_KEY", "sk-from-env")
    make().run(task_id="t1")
    assert sent[0]["x-api-key"] == "sk-from-env"


@both
def test_an_access_token(make: Make, sent: List[httpx.Headers]) -> None:
    make(access_token=TOKEN).run(task_id="t1")
    assert sent[0]["authorization"] == f"Bearer {TOKEN}" and "x-api-key" not in sent[0]


@both
def test_an_access_token_function_is_called_for_each_request(make: Make, sent: List[httpx.Headers]) -> None:
    tokens = iter(["zoa_first", "zoa_second"])
    tool = make(access_token=lambda: next(tokens))
    tool.run(task_id="t1")
    tool.run(task_id="t2")
    assert [headers["authorization"] for headers in sent] == ["Bearer zoa_first", "Bearer zoa_second"]


@both
def test_the_stored_account_wins_over_the_environment(
    make: Make, sent: List[httpx.Headers], signed_in: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ZEBRACAT_API_KEY", "sk-from-env")
    make(auth="account").run(task_id="t1")
    assert sent[0]["authorization"] == "Bearer zoa_stored" and "x-api-key" not in sent[0]


@both
def test_a_stored_account_is_never_used_unasked(make: Make, sent: List[httpx.Headers], signed_in: None) -> None:
    with pytest.raises(ZebracatError) as error:
        make().run(task_id="t1")
    for way in ("ZEBRACAT_API_KEY", 'auth="account"', "access_token"):
        assert way in str(error.value)
    assert sent == []


@both
def test_account_without_a_sign_in_names_the_login_command(make: Make, sent: List[httpx.Headers]) -> None:
    with pytest.raises(ZebracatError, match="python -m zebracat login"):
        make(auth="account").run(task_id="t1")


@both
@pytest.mark.parametrize(
    "ways",
    [
        {"api_key": KEY, "access_token": TOKEN},
        {"api_key": KEY, "auth": "account"},
        {"access_token": TOKEN, "auth": "account"},
    ],
)
def test_two_ways_at_once_is_an_error(make: Make, ways: Dict[str, Any], sent: List[httpx.Headers], signed_in: None) -> None:
    with pytest.raises(ZebracatError) as error:
        make(**ways).run(task_id="t1")
    assert KEY not in str(error.value) and TOKEN not in str(error.value)
    assert sent == []


@both
@pytest.mark.parametrize("ways", [{"access_token": TOKEN}, {"auth": "account"}])
def test_a_client_takes_no_second_sign_in(make: Make, ways: Dict[str, Any], sent: List[httpx.Headers]) -> None:
    client = one_tool(api_key=KEY).client
    with pytest.raises(ZebracatError, match="client"):
        make(client=client, **ways)


def test_secrets_stay_out_of_repr_and_saved_data(sent: List[httpx.Headers]) -> None:
    # CrewAI 1.0 cannot write its own args_schema and cache_function as JSON.
    for tool in (
        ZebracatPlanVideoTool(api_key=KEY),
        ZebracatPlanVideoTool(access_token=TOKEN),
        ZebracatPlanVideoTool(access_token=lambda: TOKEN),
        *zebracat_tools(api_key=KEY),
        *zebracat_tools(access_token=TOKEN),
    ):
        tool.client  # the client holds the secret too
        for text in (repr(tool), str(tool), repr(tool.model_dump()), tool.model_dump_json(exclude={"args_schema", "cache_function"})):
            assert KEY not in text and TOKEN not in text
        assert not {"api_key", "access_token"} & set(tool.model_dump())


def test_a_wrong_value_is_not_printed(sent: List[httpx.Headers]) -> None:
    with pytest.raises(ValidationError) as error:
        ZebracatGetVideoTool(access_token={"access_token": TOKEN})
    assert TOKEN not in str(error.value)


@both
def test_saved_data_keeps_the_choice_of_the_account(make: Make, sent: List[httpx.Headers], signed_in: None) -> None:
    assert make(auth="account").model_dump()["auth"] == "account"


def test_the_key_is_optional_for_crewai() -> None:
    assert [(var.name, var.required) for var in ZebracatGetVideoTool().env_vars] == [("ZEBRACAT_API_KEY", False)]
