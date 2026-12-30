# Changelog

## 0.2.0 (unreleased)

### Added
- `auth="account"` on every tool and on `zebracat_tools()`: use the sign-in that `python -m zebracat login` stored on
  this computer.
- `access_token` on the same places: an OAuth token, or a function that returns one and is called before each request.

### Changed
- Needs `zebracat` 0.4.0 or newer.
- The tools declare `ZEBRACAT_API_KEY` to CrewAI as optional, because it is no longer the only way in.
- A validation error no longer prints the value it was given, which could be a key.

## 0.1.0 (2026-12-22)

- First release: `ZebracatPlanVideoTool`, `ZebracatAnswerQuestionTool`, `ZebracatGenerateVideoTool`,
  `ZebracatGetVideoTool` and `zebracat_tools()`.
