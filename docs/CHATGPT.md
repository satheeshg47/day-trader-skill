# Using Day Trader Skill with ChatGPT

The skill markdown is portable operating guidance, not a Claude-only executable plugin. In ChatGPT, paste the relevant SKILL.md into a Project or Custom GPT instructions, then expose the Python operations through Code Interpreter, a configured Action, or an external runtime. Mentioning a local script in markdown does not execute it.

## Suggested narrow tool surface
- market_symbol(market, exchange, symbol)
- market_session(market, timestamp)
- scan(market, symbols, setup) -> timestamped candidates and source metadata
- news_check(market, symbols) -> headlines/filings with timestamps and URLs
- plan_entry(candidate), plan_exit(entry, stop_rule, target_rule)
- simulate(plan, historical_bars, seed)
- size_position(account, risk_fraction, entry, stop, lot_size)
- risk_gate(order, limits, quote_timestamp) -> PASS/BLOCK
- paper_submit(order) -> local simulated fill only

Validate schemas, reject unknown markets, and include provider/as-of timestamps. Missing or stale data is a block, not a pass.

## Workflow
1. Select US or IN and, for India, NSE or BSE. Never infer market from ticker.
2. Scan and check news/catalysts; then plan entry and exit.
3. Run historical simulation, position sizing and risk gate.
4. Use dry-run/paper mode. Live brokerage tools must be separate, disabled by default, and require per-order user confirmation plus broker-side approval.

US uses America/New_York and USD. IN uses Asia/Kolkata, INR and .NS/.BO symbol suffixes. Tick size, lot size, margin, circuit limits, settlement and taxes are instrument- and date-specific: fetch current official/broker metadata and fail closed if unavailable. The included baseline is not regulatory advice.

ChatGPT does not automatically run local scripts. Configure Actions or an external service; never put broker credentials in prompts.


## ChatGPT Actions and OpenAI tool calling

The API wrapper is `trader/api.py`. It exposes only health, report retrieval, paper pipeline execution and instrument-metadata validation. There is no live-order route. It requires `TRADER_API_TOKEN` (at least 32 random characters), enforces bearer authentication on every non-health route, limits request bodies to 64 KiB and must be placed behind HTTPS.

- Import `docs/openapi.yaml` into a Custom GPT Action after deploying the API to a public HTTPS host. Replace `https://YOUR-HTTPS-HOST` with the deployed base URL and configure Bearer authentication with the same secret as `TRADER_API_TOKEN`.
- For the OpenAI API / Responses API, use the function definitions in `docs/openai-tools.json` and route function calls to the matching `/v1` endpoint.
- The `confirm_paper` field defaults to false. Ask the user before setting it true. It means local paper fill or the fixed US Alpaca paper endpoint only, never a live order.
- Keep `APCA_API_KEY_ID` and `APCA_API_SECRET_KEY` in server environment secrets only. The Alpaca adapter is US-only and hardcodes the paper endpoint. Do not put secrets in GitHub files or GPT instructions.
- For India, `trader/instruments.json` must contain current source-attributed metadata imported using `python trader/metadata.py`. If the calendar year or metadata is unverified, the API returns a block.

### Deploy locally or behind a trusted HTTPS proxy

```sh
export TRADER_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(40))')"
python trader/api.py
```

The built-in server is HTTP only. Do not expose port 8080 directly to the internet; terminate TLS at a trusted reverse proxy or deploy the Dockerfile to a managed HTTPS container service. Configure `TRADER_CONFIG`, `TRADER_METADATA`, and `TRADER_REPORT_PATH` as environment variables where needed.

### Direct runner without a hosted API

ChatGPT does not execute local repository scripts merely because the repository is linked. On Android, run the CLI in Termux or use GitHub Actions manual dispatch. The CLI and API are separate execution options.
