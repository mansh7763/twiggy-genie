const EDIT = /^(make (it|that)|swap|replace|remove|drop|change|add one more|one more)\b/i;
const VAGUE = /^(order\s+|get me\s+|i want\s+)?(something|anything)(\s+(nice|good|tasty|to eat))?[.!?]*$/i;

/** A hint for the model, never an override. */
export function askHint(text: string, cartIsEmpty: boolean): string | null {
  if (cartIsEmpty && EDIT.test(text.trim())) {
    return "The cart is empty, so there is nothing to edit. Ask the user one question about what they mean.";
  }
  if (VAGUE.test(text.trim())) return "The request names no food or mood. Ask exactly one short question.";
  return null;
}
