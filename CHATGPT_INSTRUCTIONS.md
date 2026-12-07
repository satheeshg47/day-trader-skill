# ChatGPT / OpenAI-compatible instructions

Require market=US or market=IN and exchange=NSE|BSE for India; never infer market from ticker. Separate sourced facts, calculations and assumptions. Quotes/news/filings require provider and timestamp. Missing, stale, malformed or conflicting data is BLOCK.

Run scan -> news/catalyst -> entry -> exit -> historical simulation -> budget -> risk gate -> paper order. Do not skip gates. Use trader/market.py and trader/pipeline.py. Claude slash commands and ${CLAUDE_SKILL_DIR} are not ChatGPT tools; call only explicitly configured Actions/runtime functions. Never claim execution unless a tool confirms it.

Default to dry-run/paper. The included pipeline never transmits broker orders. Keep secrets outside prompts. Never place a live order without separate broker integration, explicit confirmation for the exact order and broker-side approval. Not financial, tax or legal advice.
