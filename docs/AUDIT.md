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


## Full Python source-code audit (follow-up branch)

This section records the source-level review of each shipped implementation, not only the skill markdown. Files reviewed: each listed `*.py` entry point, its pure-function helpers, CLI parsing, bundled config and fixtures, plus the existing unittest modules. Findings are limited to behaviors visible in the repository source; external provider behavior is treated as untrusted.

| Skill / source | Severity | Root cause in implementation | Consequence / action |
|---|---|---|---|
| trader-scanner / `trader-scanner/scan.py` | High | Universe downloader is Nasdaq Trader specific; `to_yahoo` originally replaced every dot with a dash; daily-bar completion and session filtering call New York conversion and finite NYSE calendar tables. | NSE/BSE symbols were malformed and Indian session cutoffs were wrong. Shared market context now preserves `.NS/.BO`, supplies IST sessions and supports explicit symbol lists. There is no official NSE/BSE universe downloader yet. |
| trader-news / `trader-news/news.py` | High | Yahoo RSS URL was US-region oriented; ticker conversion replaced dots; SEC CIK/8-K lookup is US-filer-only and requires a configured SEC User-Agent. | Indian headlines could be missing or queried against the wrong symbol, while SEC lookups are not meaningful for Indian issuers. CLI now uses the India RSS region and disables SEC for IN. The orchestrator validates publication timestamps and uses the skill's dedupe/window logic. |
| trader-entry / `trader-entry/entry.py` | High | `evaluate` derives the session, opening range, bar slots, entry cutoff and early-close behavior from New York time and NYSE constants; Yahoo class-share conversion changed any dot to a dash. | A valid Indian 09:15-15:30 session could be classified as closed or have incorrect bars/cutoffs. Runtime context now supplies IST session times and suffix-preserving Yahoo symbols. The orchestrator still requires complete intraday bars and a fresh quote. |
| trader-exit / `trader-exit/exit.py` | High | `compute` uses cent-based `cents/floor_cents` rounding and dollar-formatted explanations; the chart symbol path converted dots to dashes. | Indian stop/target levels could violate an instrument's ₹ tick size. The shared orchestrator re-rounds entry upward, stop downward and target upward using verified metadata. Standalone IN CLI requires explicit `--tick-size`. |
| trader-timemachine / `trader-timemachine/timemachine.py` | High | Replay grid uses NYSE open/close minutes, 78 five-minute bars, NYSE early-close dates and Yahoo symbol formatting. Monte Carlo assumes each sampled OHLC tuple is a relative price multiplier. | Indian sessions have 75 five-minute bars and different local dates; feeding absolute OHLC instead of relative multipliers would corrupt simulation. Runtime context sets the 75-bar IST session and suffix-preserving chart URLs. The orchestrator builds relative OHLC ratios before calling `simulate`. |
| trader-risk / `trader-risk/check.py` | Critical | Default limits are named and interpreted in USD; ticker validation is US-centric; freshness is deliberately permissive when `price_times=None`; session window and holiday messages assume NYSE. | Calling the original function without timestamps can treat any supplied quote as fresh. It cannot be used as an INR risk gate without explicit market context and metadata. The orchestrator always supplies quote timestamps, uses explicit INR risk/notional caps and invokes the risk checker after shared market gates. Standalone IN CLI is blocked pending a dedicated INR config surface. |
| trader-budget / `trader-budget/size.py` | High | Size calculations and config keys are USD-named, round to cents and assume whole shares rather than instrument lot multiples. | Direct reuse can under/over-size Indian positions and violate lot/tick constraints. The orchestrator uses shared lot-aware sizing with verified tick, lot and margin fields, then cross-checks the existing `shares_for` helper. Standalone IN CLI is blocked until its config is metadata-aware. |
| trader-broker / `trader-broker/ticket.py` | Critical | Ticket payload and approval flow are designed around existing US broker connectors and US order schema; a human `yes` approves the generated connector action, not an Indian broker sandbox. | It is unsafe to interpret an approval as an Indian broker paper route. Indian approval now fails closed. A separate Alpaca adapter is restricted to the fixed paper endpoint; local INR paper ledger is the India path. No live order endpoint is implemented. |
| trader-alerts / `trader-alerts/alerts.py` | High | Market status, time alerts and text assume New York; Stooq URL hardcodes the `.us` suffix; Yahoo symbol conversion replaced dots. | India alerts could use wrong time or wrong ticker and Stooq cannot price NSE/BSE. Runtime context now switches to IST, preserves Yahoo suffixes and rejects Stooq in IN. The orchestrator calls the rule validator and evaluator using the verified market clock. |
| trader-analyst / `trader-analyst/facts.py` | Medium / jurisdictional | Company facts are fetched from SEC XBRL `companyfacts` and CIK ticker mapping; foreign issuers and many ETFs have no matching SEC facts. | It is not an Indian financial-statement adapter. Kept US-only and made opt-in in the orchestrator; SEC User-Agent remains required. A future India adapter must use exchange/company filings and normalize accounting units and periods. |
| trader-pelosi / `trader-pelosi/ptr.py` | Medium / jurisdictional | Parser reads US House Personal Financial Disclosure/PTR index and PDF text, and first-run state limits results to a recent lookback. | It cannot be applied to Indian issuers or Indian insider/promoter disclosures. Kept US-only, optional and informational; never a trade signal or risk override. |

### Cross-cutting defects and safeguards

1. **Timezone and calendars:** Several scripts duplicated New York DST/session logic. The new `trader/context.py` applies the shared market clock to the original CLI functions when `--market IN` is selected. US invocations retain their original named holiday and early-close behavior. The shared calendar only marks the Indian 2026 exchange calendars as verified; later years block until official dates are loaded. Special sessions such as Muhurat trading are not assumed to follow regular hours.
2. **Yahoo symbol normalization:** The original blanket dot-to-dash conversion corrupted NSE/BSE suffixes. The affected converters now preserve `.NS` and `.BO`. Yahoo endpoints are unofficial, subject to throttling and do not guarantee real-time execution quotes.
3. **Freshness and schema:** The new adapter validates chart shape, timestamps and non-empty bars, limits response size, retries transient HTTP 429/5xx/network failures, and marks freshness separately from provider identity. A stale or future quote blocks the orchestrator. Missing news publication times also block the candidate.
4. **Instrument metadata:** No default Indian tick size, lot size or margin is invented. `trader/metadata.py` imports an exchange/broker CSV using explicit column mapping and provenance. Metadata without HTTPS source, timezone-aware as-of, matching currency, positive tick/lot/margin, or within freshness window is rejected. The user must supply a currently published official/broker file; the repository does not bundle fabricated live instrument rows.
5. **Sizing:** Buy entry prices round up to tick; protective stops round down; targets round up. Position quantity is rounded down to a whole lot and constrained by both loss budget and cash/notional limits. Derivatives, options, shorting and leverage are not enabled by default.
6. **Broker safety:** Local paper mode is default. The optional US Alpaca adapter uses a hard-coded `paper-api.alpaca.markets` URL and environment-only credentials. Indian execution is local paper ledger only because no verified general-purpose Indian broker paper sandbox is configured here. There is no live endpoint in this project.
7. **Research applicability:** SEC XBRL and House PTR tools remain US-only. Their absence for IN is reported as not applicable, not silently treated as a successful Indian fundamental/insider check.
8. **Python:** The original skill directories retain their Python 3.8-compatible syntax contract. New market runtime code avoids `zoneinfo` and uses explicit DST conversion plus fixed IST offset.

### Orchestration wiring status

The orchestrator dynamically loads all eleven original skill modules. It calls scanner setup detection, news deduplication/time-window selection, entry evaluation, exit planning, Monte Carlo simulation, budget helper cross-check, the original risk checker with explicit quote timestamps, broker fingerprinting, alert validation/evaluation, and optional SEC/House research. SEC and House modules are explicitly skipped for India. India risk and sizing are supplied by the shared market-aware gates, not by the old USD-only standalone CLIs.

The orchestrator is a research-to-paper pipeline, not a production broker execution service. It requires an open regular session, verified calendar year, fresh Yahoo quote, timestamped news feed, valid instrument metadata for India, passing simulation and risk gates, cash and position limits. It never transmits a live order. Yahoo is not an exchange-authoritative quote feed and must not be used as an execution guarantee.
