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
GitHub API access worked. Direct git clone in the interactive runtime failed because DNS resolution for github.com failed, but the repository's GitHub Actions runner successfully checked out the PR and ran the complete offline suite: 321 tests passed at commit 500361ec1c43dfb82e429b196a7d190b71d3c4f9. The isolated dual-market test module also passed locally (8 tests). The original skill implementations were not line-by-line modified; this is a documented architecture/instruction audit plus new shared market primitives. Do not interpret illustrative holiday entries as complete exchange calendars.

## Automation scope boundary

The new pipeline is a fail-closed candidate/risk gate and scheduled dry-run report generator. It does not yet call all eleven original scripts as a single end-to-end live-data pipeline, does not provide an Indian market data/news/filings adapter, and does not connect an Indian broker. Existing scanner/news/entry/exit/simulation/alerts remain separately invoked skills. A production end-to-end pipeline requires provider adapters, verified exchange calendars and instrument metadata, plus broker-specific paper-account integration. This branch intentionally does not enable live execution.
