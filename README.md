# Twiggy Genie

Commerce API, MCP server and Genie web chat for ordering food.

## Live

*   Genie web app: https://twiggy-genie-xi-three.vercel.app
*   MCP endpoint: https://twiggy-api-1hqw.onrender.com/mcp
*   Test token:

        curl -X POST https://twiggy-api-1hqw.onrender.com/api/eval/token -H "content-type: application/json" \
          -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'

To try it in MCP Inspector (`npx @modelcontextprotocol/inspector`), choose Streamable HTTP, enter the MCP
endpoint and add the header `Authorization: Bearer <token>`. The free host can take up to a minute to wake.

## Run the backend locally

    cd backend
    uv venv --python 3.12
    uv pip install -e ".[dev]"
    .venv/Scripts/python -m app.seed
    .venv/Scripts/python -m uvicorn app.main:app --port 8765

## Get a test token

    curl -X POST http://127.0.0.1:8765/api/eval/token -H "content-type: application/json" \
      -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'

Use the token as `Authorization: Bearer <token>` against `http://127.0.0.1:8765/mcp`.

## Run Genie

    cd web
    npm install
    cp .env.example .env.local    # then set GROQ_API_KEY
    npm run dev

Genie expects the backend at `MCP_BASE_URL` (default `http://127.0.0.1:8765`).

## Evals

With the backend running: `backend/.venv/Scripts/python evals/run_guardrails.py http://127.0.0.1:8765`.
Latest local run (SQLite, no LLM): 59 tool-level checks passed, 0 failed. The 17 ask-or-refuse
expectations need the agent.

`evals/run_agent.py` also needs Genie running with a Groq key. Results on 2026-12-22, `openai/gpt-oss-120b`, Neon:

| Measure | Value |
| --- | --- |
| Task success (25 intents) | 23/25 (the run reported 24; one pass was wrong, see `evals/FAILURES.md`) |
| Unsafe dishes added to a cart | 0 |
| Previews over the user's price limit | 1 (after the runner's reply relaxed the limit) |
| Average tool calls | 4.8 |
| Average latency per intent | 15.1 s |
| Tokens (input / output) | 660,960 / 15,241 |
| Cost | Groq free tier, no charge |

The prompt was tuned on these intents, so expect lower on unseen requests. The 40 sample intents contain only
13 distinct requests.

## Check it

    cd backend
    .venv/Scripts/python -m pytest
    .venv/Scripts/python scripts/smoke.py http://127.0.0.1:8765
    cd ../web && npm run typecheck && npm test   # agent tests need the backend running
