from __future__ import annotations

import json
from typing import Callable, List, Literal, Optional, Type, Union

from crewai.tools import BaseTool
from crewai.tools.base_tool import EnvVar
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr
from zebracat import Zebracat, ZebracatError

from crewai_zebracat import _video

AccessToken = Union[str, Callable[[], str]]

_ENV = [
    EnvVar(
        name="ZEBRACAT_API_KEY",
        description="Zebracat API key from studio.zebracat.ai/developers. Not needed with auth or access_token.",
        required=False,
    )
]


class _ZebracatTool(BaseTool):
    """Shared client handling. Pass one of ``client``, ``api_key``, ``access_token`` or ``auth="account"``, or set
    ``ZEBRACAT_API_KEY``. The ``zebracat`` package checks them when the tool is first used."""

    # hide_input_in_errors: a validation error would otherwise print the key or token it was given.
    model_config = ConfigDict(arbitrary_types_allowed=True, hide_input_in_errors=True)

    env_vars: List[EnvVar] = Field(default_factory=lambda: list(_ENV))
    api_key: Optional[str] = Field(default=None, exclude=True, repr=False)
    access_token: Optional[AccessToken] = Field(default=None, exclude=True, repr=False)
    # Not a secret: it stays in saved data, so a crew restored from a checkpoint keeps paying from the same place.
    auth: Optional[Literal["account"]] = None
    _zebracat: Optional[Zebracat] = PrivateAttr(default=None)

    def __init__(self, client: Optional[Zebracat] = None, **data: object) -> None:
        super().__init__(**data)
        if client is not None:
            _refuse_two_sign_ins(self.access_token, self.auth)
        self._zebracat = client

    @property
    def client(self) -> Zebracat:
        if self._zebracat is None:
            self._zebracat = Zebracat(api_key=self.api_key, access_token=self.access_token, auth=self.auth)
        return self._zebracat


def _refuse_two_sign_ins(access_token: Optional[AccessToken], auth: Optional[str]) -> None:
    if access_token is not None or auth is not None:
        raise ZebracatError("Pass either client or access_token/auth, not both: the client is already signed in.")


class PlanVideoInput(BaseModel):
    brief: str = Field(
        description="What the video is about, in the user's words: an idea, a full script or a link to an article."
    )
    seconds: Optional[float] = Field(default=None, description="Length to aim for, in seconds. Leave out to let the plan decide.")
    aspect: Optional[Literal["vertical", "horizontal", "square"]] = Field(
        default=None, description="vertical (9:16, TikTok, Reels, Shorts), horizontal (16:9, YouTube) or square (1:1)."
    )
    media_type: Optional[str] = Field(
        default=None, description="Kind of footage, for example ai_video or ai_image. Leave out to let the plan decide."
    )
    language: Optional[str] = Field(default=None, description="Spoken language by name, for example english or spanish.")


class ZebracatPlanVideoTool(_ZebracatTool):
    name: str = "zebracat_plan_video"
    description: str = (
        "Plan an AI video with Zebracat from an idea, a script or an article link: writes the script, picks the "
        "shots, voice and music, and returns the plan's title, length and exact price with a task_id. Planning is "
        "free. Show the price to the user before calling zebracat_generate_video."
    )
    args_schema: Type[BaseModel] = PlanVideoInput

    def _run(
        self,
        brief: str,
        seconds: Optional[float] = None,
        aspect: Optional[str] = None,
        media_type: Optional[str] = None,
        language: Optional[str] = None,
    ) -> str:
        result = _video.plan_video(self.client, brief, seconds=seconds, aspect=aspect, media_type=media_type, language=language)
        return json.dumps(result)


class AnswerQuestionInput(BaseModel):
    task_id: str = Field(description="The task_id from zebracat_plan_video.")
    question_id: str = Field(description="The id of the question the plan asked.")
    answer: str = Field(description="The user's answer: one of the question's options, or their own words.")


class ZebracatAnswerQuestionTool(_ZebracatTool):
    name: str = "zebracat_answer_question"
    description: str = (
        "When a Zebracat plan has phase needs_input, it asks the user one question. Send the user's answer here; "
        "it returns the finished plan and its price. Spends nothing."
    )
    args_schema: Type[BaseModel] = AnswerQuestionInput

    def _run(self, task_id: str, question_id: str, answer: str) -> str:
        return json.dumps(_video.answer_question(self.client, task_id, question_id, answer))


class GenerateVideoInput(BaseModel):
    task_id: str = Field(description="The task_id of a plan the user approved.")
    wait: bool = Field(default=True, description="Wait for the finished MP4 (several minutes). False returns at once.")


class ZebracatGenerateVideoTool(_ZebracatTool):
    name: str = "zebracat_generate_video"
    description: str = (
        "Make the video from a Zebracat plan and return its MP4 link and editor link. This spends the price "
        "zebracat_plan_video showed, from the account's balance: call it only after the user said yes to that price."
    )
    args_schema: Type[BaseModel] = GenerateVideoInput

    def _run(self, task_id: str, wait: bool = True) -> str:
        return json.dumps(_video.generate_video(self.client, task_id, wait=wait))


class GetVideoInput(BaseModel):
    task_id: str = Field(description="The task_id of a Zebracat video.")


class ZebracatGetVideoTool(_ZebracatTool):
    name: str = "zebracat_get_video"
    description: str = (
        "Check a Zebracat video by task_id: its phase, price, question, MP4 link once completed, or error. Spends nothing."
    )
    args_schema: Type[BaseModel] = GetVideoInput

    def _run(self, task_id: str) -> str:
        return json.dumps(_video.get_video(self.client, task_id))


def zebracat_tools(
    api_key: Optional[str] = None,
    client: Optional[Zebracat] = None,
    *,
    access_token: Optional[AccessToken] = None,
    auth: Optional[Literal["account"]] = None,
) -> List[BaseTool]:
    """The four Zebracat tools sharing one client: plan, answer, generate, check."""
    if client is not None:
        _refuse_two_sign_ins(access_token, auth)
    shared = client or Zebracat(api_key=api_key, access_token=access_token, auth=auth)
    tools: List[BaseTool] = []
    for tool_class in (ZebracatPlanVideoTool, ZebracatAnswerQuestionTool, ZebracatGenerateVideoTool, ZebracatGetVideoTool):
        tool = tool_class(auth=auth)
        tool._zebracat = shared
        tools.append(tool)
    return tools
