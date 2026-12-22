# Twiggy Genie

Commerce API, MCP server and Genie web chat for ordering food.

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

`evals/run_agent.py` also needs Genie running with a Groq key. It has not been run yet, so there are no agent numbers.

## Check it

    cd backend
    .venv/Scripts/python -m pytest
    .venv/Scripts/python scripts/smoke.py http://127.0.0.1:8765
    cd ../web && npm run typecheck && npm test   # agent tests need the backend running
