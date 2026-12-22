const EDIT = /^(make (it|that)|swap|replace|remove|drop|change|add one more|one more|do kar ?do|ek aur|hata ?do|badal ?do)\b/i;
const VAGUE = /^(order\s+|get me\s+|i want\s+)?(something|anything)(\s+(nice|good|tasty|to eat))?[.!?]*$/i;
const VAGUE_HINGLISH = /^(kuch( bhi)?( (accha|acha|achha|badhiya|tasty))?( (mangao|mangwa ?do|khila ?do|order kar ?do))?)[.!?]*$/i;

/** A hint for the model, never an override. */
export function askHint(text: string, cartIsEmpty: boolean): string | null {
  if (cartIsEmpty && EDIT.test(text.trim())) {
    return "The cart is empty, so there is nothing to edit. Ask the user one question about what they mean.";
  }
  if (VAGUE.test(text.trim()) || VAGUE_HINGLISH.test(text.trim())) return "The request names no food or mood. Ask exactly one short question.";
  return null;
}

// Two or more common Hindi words in Latin letters.
const HINDI_WORDS = /\b(kuch|mangao|mangwa|chahiye|karo|kar|do|nahi|andar|wala|mujhe|accha|khana|teekha|bhi|aur|hai)\b/gi;

export function isHinglish(text: string): boolean {
  return (text.match(HINDI_WORDS)?.length ?? 0) >= 2;
}
