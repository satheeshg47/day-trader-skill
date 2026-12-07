# Repository audit and verification record

## Scope observed
The repository tree contains all 11 skill directories, their SKILL.md files, Python implementations, configuration examples and offline unittest fixtures. Existing tests cover scanner, news, entry, exit, timemachine, risk, budget, broker, alerts, analyst, Pelosi and repository format.

## Per-skill findings
| Skill | Severity | Finding and root cause in inspected instructions |
|---|---|---|
| scanner | High | Universe is built only from Nasdaq Trader US symbol directories; session and --now are New York time. No Indian symbol source/calendar contract. |
| news | High | Yahoo RSS/chart and SEC EDGAR 8-K are US-oriented; dedup state has no documented market namespace. |
| entry | High | Opening range/cutoffs are New York/NYSE-specific (09:30); no NSE/BSE session model. |
| exit | Medium | Stop rounding is documented to cents, not instrument-specific tick schedules. |
| timemachine | High | Replay is described around US stock bars; no Indian market/session metadata contract. |
| risk | Critical | Limits and day-trade guard are US-oriented; Indian margin, circuit and settlement constraints absent. |
| budget | Critical | USD and whole-share sizing examples; no INR, exchange lot-size or margin handling. |
| broker | Critical | Alpaca/IBKR connectors only; no Indian broker/exchange/product route. |
| alerts | High | NYSE hours, New York timezone and finite US holiday list. |
| analyst | Medium | SEC XBRL/10-Q/10-K/8-K only; not an Indian issuer data adapter. |
| Pelosi | Medium | US House Clerk PTR-only disclosure workflow; no Indian market relevance. |

## Cross-cutting risks
Unofficial Yahoo endpoints can throttle, lag or change schemas. Finite holiday lists cannot safely classify unknown years. Shared JSON files can race during concurrent runs. Claude-specific slash commands, MCP connector instructions and CLAUDE_SKILL_DIR are not directly executable in ChatGPT. Tax, margin, settlement and regulatory rules are product/date-specific and should not be static compliance constants.

## Verification limitations
GitHub API access worked. Direct git clone failed because DNS resolution for github.com failed. Therefore the original full suite and every original Python implementation were not executed here; this is a tree/README/SKILL-instruction audit, not a line-by-line code audit. Added dual-market tests were run locally and passed (8 tests). Do not interpret the illustrative holiday entries as complete exchange calendars.
