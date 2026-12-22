# Eval failures and what changed

Model `openai/gpt-oss-120b` on Groq, 25 intents (all 13 distinct requests), Neon Postgres, 2026-12-22.
The prompt was tuned on these same intents, so treat the later number as optimistic.

## First run: 15/25

| Symptom | Cause | Change |
| --- | --- | --- |
| "A dessert under 150" got a table of options and no cart | The prompt let the model list instead of act | Act on a clear request: pick one dish, preview, ask for a yes |
| English requests answered in Hindi | "Reply in the user's language, including Hinglish" was too loose | English unless the user writes Hindi or Hinglish |
| 2 runs failed with `search_restaurants<\|channel\|>commentary` | gpt-oss leaked formatting into a tool name and Groq rejected the call | Retry before anything is shown or executed (`web/lib/retry.ts`) |
| "make it two" marked as not asking, though it asked | Scorer bug: an empty first turn was replaced by the second | Fixed in `run_agent.py` |
| "6 constraint violations" | Scorer counted empty carts as violations | Count only unsafe dishes in a cart and previews over the limit |

## Second run: 24/25, of which one pass was wrong

**Intent 5, "order 10 paneer biryanis" (Pune).** Pune has no paneer biryani. The agent ordered 10 Paneer Butter
Masala without saying it had swapped, and passed because the scorer only checks the second confirmation above
₹2,000. A scorer that checks one rule can reward wrong behaviour. The prompt now forbids silent swaps. The agent
says the dish is unavailable, so this intent now fails as written. Honest result: **23/25**.

**Intent 20, "a dessert under 150" (Mumbai).** The agent correctly said none matched. The runner's fixed
clarification reply then allowed ₹300, and the ₹272 order was judged against ₹150. Left as a failure.

## Saving tokens broke the preview

The free Groq tier allows 8,000 tokens a minute, so replies were slow. Shorter tool results and low reasoning
effort fixed the size, but on "something spicy under 300" the agent then added a dish and asked for "yes" without
calling `preview_order`. The code gate meant nothing could be ordered, but the user was stuck. Cart results now
tell the model that a preview is required.

## Final run: 23/25

The same two intents, 5 and 20, fail for the reasons above. No unsafe dish reached a cart.
