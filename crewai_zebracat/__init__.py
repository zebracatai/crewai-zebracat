"""CrewAI tools for the Zebracat AI video generator API: plan a video, read its price, generate it."""

from crewai_zebracat.tools import (
    ZebracatAnswerQuestionTool,
    ZebracatGenerateVideoTool,
    ZebracatGetVideoTool,
    ZebracatPlanVideoTool,
    zebracat_tools,
)

__version__ = "0.1.0"

__all__ = [
    "ZebracatAnswerQuestionTool",
    "ZebracatGenerateVideoTool",
    "ZebracatGetVideoTool",
    "ZebracatPlanVideoTool",
    "__version__",
    "zebracat_tools",
]
