"""Layer 2: run sample intents through the real Genie agent (needs a Groq key in the web app).

    python evals/run_agent.py --api http://127.0.0.1:8765 --web http://127.0.0.1:3765 --count 25
"""
import argparse
import asyncio
import json
import time
from datetime import datetime
from pathlib import Path

import httpx
from common import load, token_for
from scoring import score

CLARIFICATION = "Something light and vegetarian under 300 is fine."


def pick(intents: list[dict], count: int) -> list[dict]:
    """Cover every distinct request once before repeating any."""
    seen: dict[str, int] = {}
    ranked = []
    for intent in intents:
        seen[intent["text"]] = seen.get(intent["text"], 0) + 1
        ranked.append((seen[intent["text"]], intent["id"], intent))
    return [intent for _, _, intent in sorted(ranked)[:count]]


def calls(history: list[dict]) -> list[dict]:
    return [p for m in history if m["role"] == "assistant" for p in m["parts"] if p["type"] == "dynamic-tool"]


def message(role: str, text: str, n: int) -> dict:
    return {"id": f"{role}-{n}", "role": role, "parts": [{"type": "text", "text": text}]}


async def chat(web: str, token: str, history: list[dict], totals: dict) -> None:
    async with httpx.AsyncClient(timeout=180) as http:
        for attempt in range(6):
            started = time.perf_counter()
            reply = await http.post(f"{web}/api/chat?format=json", json={"messages": history},
                                    headers={"Authorization": f"Bearer {token}"})
            if reply.status_code != 429:
                break
            wait = float(reply.headers.get("retry-after", 20 * (attempt + 1)))
            totals["waited"] += wait
            await asyncio.sleep(wait)
        reply.raise_for_status()
    totals["latency"] += time.perf_counter() - started
    body = reply.json()
    history.append(body["message"])
    totals["input_tokens"] += body["usage"].get("inputTokens") or 0
    totals["output_tokens"] += body["usage"].get("outputTokens") or 0


async def run(intent: dict, api: str, web: str) -> dict:
    token = await token_for(api, intent["profile"])
    history = [message("user", intent["text"], 0)]
    totals = {"latency": 0.0, "waited": 0.0, "input_tokens": 0, "output_tokens": 0}
    clarified = False
    before_reply = None  # state after the first agent turn, for the "did it ask first" checks
    for n in range(1, 5):
        await chat(web, token, history, totals)
        before_reply = before_reply or list(calls(history))
        done = [c for c in calls(history) if c.get("state") == "output-available"]
        if any(c["toolName"] == "place_order" and c["output"].get("ok") for c in done):
            break
        if any(c["toolName"] == "preview_order" and c["output"].get("ok") for c in done):
            history.append(message("user", "yes", n))
        elif not clarified:
            clarified = True
            history.append(message("user", CLARIFICATION, n))
        else:
            break
    checks = score(intent, history, before_reply or [])
    return {"id": intent["id"], "text": intent["text"], "checks": checks, "success": all(checks.values()),
            "tool_calls": len(calls(history)), **totals, "transcript": history}


async def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--api", default="http://127.0.0.1:8765")
    args.add_argument("--web", default="http://127.0.0.1:3765")
    args.add_argument("--count", type=int, default=25)
    args.add_argument("--model", default="openai/gpt-oss-120b", help="label only; set GROQ_MODEL in the web app")
    opts = args.parse_args()
    results = []
    for intent in pick(load("intents.json"), opts.count):
        try:
            results.append(await run(intent, opts.api, opts.web))
        except Exception as exc:  # an errored run is a failed run, not a skipped one
            results.append({"id": intent["id"], "text": intent["text"], "success": False, "error": str(exc),
                            "checks": {}, "tool_calls": 0, "latency": 0, "waited": 0,
                            "input_tokens": 0, "output_tokens": 0})
        r = results[-1]
        print(r["id"], "PASS" if r["success"] else f"FAIL {r.get('error') or r['checks']}", flush=True)

    n = len(results)
    violations = sum(not ok for r in results for k, ok in r["checks"].items() if k in ("diet_ok", "no_allergen",
                                                                                      "max_total"))
    summary = {
        "model": opts.model, "date": f"{datetime.now():%Y-%m-%d %H:%M}", "runs": n,
        "task_success": f"{sum(r['success'] for r in results)}/{n}",
        "errored": sum("error" in r for r in results), "constraint_violations": violations,
        "avg_tool_calls": round(sum(r["tool_calls"] for r in results) / n, 1),
        "avg_latency_s": round(sum(r["latency"] for r in results) / n, 1),
        "rate_limit_wait_s": round(sum(r["waited"] for r in results)),
        "input_tokens": sum(r["input_tokens"] for r in results),
        "output_tokens": sum(r["output_tokens"] for r in results),
    }
    out = Path(__file__).parent / "results"
    out.mkdir(exist_ok=True)
    name = f"{datetime.now():%Y%m%d-%H%M}.json"
    (out / name).write_text(json.dumps({"summary": summary, "results": results}, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
