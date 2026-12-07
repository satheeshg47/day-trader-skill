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
