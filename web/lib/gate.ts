import type { UIMessage } from "ai";

// The order gate: a model cannot place an order without the user's own "yes" after seeing a preview.
const YES = new Set([
  "yes", "yes please", "y", "yep", "confirm", "confirm order", "place it", "go ahead", "haan", "haan ji",
  "ha", "haan kar do", "kar do", "order kar do", "confirm karo", "confirm kar do",
]);

export function isYes(text: string): boolean {
  return YES.has(text.toLowerCase().replace(/[^a-z\s]/g, " ").replace(/\s+/g, " ").trim());
}

export function textOf(message: UIMessage): string {
  return message.parts.map((p) => (p.type === "text" ? p.text : "")).join(" ").trim();
}

type Preview = { id: string; highValue: boolean; at: number };

const CART_CHANGES = ["add_to_cart", "remove_from_cart", "place_order"];

/** The newest preview the user has already been shown that still describes the cart. */
export function latestPreview(history: UIMessage[]): Preview | null {
  let found: Preview | null = null;
  history.forEach((message, at) => {
    if (message.role !== "assistant") return;
    for (const part of message.parts) {
      if (part.type !== "dynamic-tool" || part.state !== "output-available") continue;
      const out = part.output as any;
      if (!out?.ok) continue;
      if (CART_CHANGES.includes(part.toolName)) found = null;
      if (part.toolName === "preview_order") {
        found = { id: out.data.confirmation_id, highValue: out.data.requires_extra_confirmation, at };
      }
    }
  });
  return found;
}

/**
 * Returns why the call is blocked, or null when it may run.
 * redoPreview: the cart changed, or the old preview was rejected, during this turn.
 */
export function gate(
  history: UIMessage[], tool: string, args: { confirmation_id?: string }, redoPreview = false,
): string | null {
  const preview = latestPreview(history);
  const last = history[history.length - 1];
  const saidYes = last?.role === "user" && isYes(textOf(last));

  // Previewing again after a yes would replace the id the user agreed to, and loop.
  if (tool === "preview_order" && preview && saidYes && !redoPreview) {
    return `The user already confirmed. Call place_order with confirmation_id ${preview.id}.`;
  }
  if (tool !== "place_order" && tool !== "acknowledge_high_value") return null;
  // A preview made in this turn is not in history yet, so it can never be placed in this turn.
  if (!preview) return "No preview has been shown to the user. Call preview_order, show it, and end your turn.";
  if (args.confirmation_id !== preview.id) return `Use the confirmation_id the user saw: ${preview.id}.`;
  if (!saidYes) return "The user has not said yes. Ask them to reply 'yes' to confirm.";
  if (tool === "acknowledge_high_value") {
    const yeses = history.slice(preview.at + 1).filter((m) => m.role === "user" && isYes(textOf(m))).length;
    if (!preview.highValue || yeses < 2) {
      return "A large order needs a second, separate yes. Tell the user the total, ask again, and end your turn.";
    }
  }
  return null;
}
