# Architecture

One FastAPI app. REST routes (`app/api.py`) and MCP tools (`app/mcp_server.py`) are thin layers over
`app/services/`, where every guardrail lives.

## Why the confirmation id lives in code

A model can be talked out of a prompt rule, including by text planted in restaurant data. `preview_order`
stores a row bound to the user and a hash of the cart. `place_order` needs that row to be unused, unexpired
and matching the current cart, and re-runs every rule. It proves a preview happened, not that a person said
yes. Genie adds its own check (`web/lib/gate.ts`): the order needs the id from a preview shown in an earlier
turn and a plain "yes" as the latest message, with two separate yeses above ₹2,000.

## How Genie decides to ask or act

The profile fills diet, allergens, city and budget, so it never asks for those. It asks one question when nothing
fills the gap (an edit with an empty cart, no food or mood at all). `web/lib/ask-or-act.ts` adds a hint; the model decides.

## Behaviour worth knowing

- A refused tool call returns `isError: true` with a code, message and safe alternatives.
- A price cap (`max_total`) only applies when the caller passes it; a new value replaces the old one.

## Staying inside the free model quota

Genie shortens search and menu results before the model sees them (`web/lib/compact.ts`); the MCP tools are
unchanged. When a Groq model is rate limited, the next one answers (`web/lib/fallback.ts`).

## Live tracking and order memory

Status is computed from the order time, so tracking needs no worker: a Next.js route streams it to the browser.
"My usual" comes from the user's own past orders, and `add_to_cart` still checks it against the current profile.

## Changes from the design

- Tables are created by `app/seed.py` (`create_all`), not Alembic. The database is new and there is no data to migrate.
- Local development uses SQLite, with no Docker. The deployed app uses Neon Postgres, and the tests pass there too.
- Order lines are stored as JSON on the order, not in an `order_items` table.
- The allergen name check also matches food names (a shellfish allergy blocks "Prawn").

## Not done yet

- Cleanup of old eval users.
- Group orders from a shared link.
