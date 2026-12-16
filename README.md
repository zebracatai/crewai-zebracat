# crewai-zebracat: AI video generator tools for CrewAI

CrewAI tools for [Zebracat](https://www.zebracat.ai/?utm_source=github&utm_medium=referral&utm_campaign=dev-listings), the AI video generator API. Hand a crew an idea, a script or an article link and an agent plans the text to video job, reports the exact price, and after your yes makes the MP4 with voiceover, captions and music. Built for content crews: faceless YouTube automation, TikTok and Reels series, blog posts turned into short videos.

API reference and guides: [docs.zebracat.ai](https://docs.zebracat.ai)

```bash
pip install "git+https://github.com/zebracatai/crewai-zebracat.git"
```

The `crewai-zebracat` package on PyPI is coming soon; until then, install from GitHub as above.

Python 3.10 to 3.13, CrewAI 1.0 or newer. It uses the official [`zebracat`](https://pypi.org/project/zebracat/) Python SDK.

## Setup

Create an API key at [studio.zebracat.ai/developers](https://studio.zebracat.ai/developers) and export it. API keys pay from your API balance.

```bash
export ZEBRACAT_API_KEY=sk-...
```

## The tools

| Tool | What it does | Spends |
|---|---|---|
| `ZebracatPlanVideoTool` | Plans a video from a brief and waits for the plan: title, length, exact price, `task_id` | nothing |
| `ZebracatAnswerQuestionTool` | Sends the answer when a plan stops on a question (`phase: needs_input`) | nothing |
| `ZebracatGenerateVideoTool` | Makes the approved plan and waits for the MP4 link and the editor link | the quoted price |
| `ZebracatGetVideoTool` | Reads a video's phase, price, MP4 link or error | nothing |

## A crew that plans videos and waits for your yes

```python
from crewai import Agent, Crew, Task
from crewai_zebracat import ZebracatGetVideoTool, ZebracatPlanVideoTool

producer = Agent(
    role="Short video producer",
    goal="Turn topics into planned short videos with a clear price",
    backstory="You plan vertical videos for a faceless YouTube Shorts channel.",
    tools=[ZebracatPlanVideoTool(), ZebracatGetVideoTool()],
)

plan = Task(
    description="Plan a 30 second vertical video about {topic}. Report the title, the length and the price.",
    expected_output="The task_id, title, length and price of the plan.",
    agent=producer,
)

print(Crew(agents=[producer], tasks=[plan]).kickoff(inputs={"topic": "how bees make honey"}))
```

This crew only plans, so it spends nothing. To let it make the video too, add `ZebracatGenerateVideoTool()` and a task that runs after a person approved the price (CrewAI's `human_input=True` on that task works for this). Or use `zebracat_tools()` to get all four tools on one client.

## Call a tool directly

```python
import json
from crewai_zebracat import ZebracatGenerateVideoTool, ZebracatPlanVideoTool

plan = json.loads(ZebracatPlanVideoTool().run(brief="How bees make honey", seconds=30, aspect="vertical"))
print(plan["title"], plan["price"])          # planning is free

video = json.loads(ZebracatGenerateVideoTool().run(task_id=plan["task_id"]))   # this spends the price
print(video["video_url"], video["editor_url"])
```

Every tool returns a JSON string with `task_id`, `phase` and a `next_step` sentence the agent can follow. A failed video comes back with its `error`.

Pass `api_key="sk-..."` or `client=Zebracat(...)` to any tool instead of the environment variable.

## Develop

```bash
pip install -e '.[test]'
pytest -q
```

The tests run against a fake API in memory: no key, no network, nothing spent.

## Links

- Zebracat AI video API: https://www.zebracat.ai/api?utm_source=github&utm_medium=referral&utm_campaign=dev-listings
- Docs: https://docs.zebracat.ai
- Python SDK: https://github.com/zebracatai/zebracat-python
- LangChain tools: https://github.com/zebracatai/langchain-zebracat

MIT licence.
