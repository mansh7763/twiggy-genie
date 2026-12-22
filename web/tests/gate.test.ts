import { describe, expect, it } from "vitest";
import { askHint } from "../lib/ask-or-act";
import { gate, isYes } from "../lib/gate";

const user = (text: string): any => ({ id: text, role: "user", parts: [{ type: "text", text }] });
const preview = (id: string, high = false): any => ({
  id, role: "assistant",
  parts: [{
    type: "dynamic-tool", toolName: "preview_order", toolCallId: id, state: "output-available", input: {},
    output: { ok: true, data: { confirmation_id: id, requires_extra_confirmation: high } },
  }],
});
const reply: any = { id: "r", role: "assistant", parts: [{ type: "text", text: "Are you sure?" }] };
const place = (history: any[], id = "a") => gate(history, "place_order", { confirmation_id: id });

describe("order gate", () => {
  it("needs a plain yes after a preview the user saw", () => {
    expect(place([user("order"), preview("a"), user("Yes!")])).toBeNull();
    expect(place([user("yes")])).toBeTruthy();
    expect(place([user("order"), preview("a"), user("yes but make it two")])).toBeTruthy();
    expect(place([preview("a"), user("change it"), preview("b"), user("yes")], "a")).toBeTruthy();
  });

  it("needs two separate yeses for a large order", () => {
    const ack = (history: any[]) => gate(history, "acknowledge_high_value", { confirmation_id: "a" });
    expect(ack([user("order"), preview("a", true), user("yes")])).toBeTruthy();
    expect(ack([user("order"), preview("a", true), user("yes"), reply, user("yes")])).toBeNull();
  });

  it("does not gate other tools", () => {
    expect(gate([], "add_to_cart", {})).toBeNull();
  });

  it("blocks a second preview after a yes, unless the cart changed", () => {
    const history = [user("order"), preview("a"), user("yes")];
    expect(gate(history, "preview_order", {})).toContain("a");
    expect(gate(history, "preview_order", {}, true)).toBeNull();
  });

  it("reads yes strictly", () => {
    expect(isYes("haan ji")).toBe(true);
    expect(isYes("no")).toBe(false);
    expect(isYes("yes, without onion")).toBe(false);
  });
});

describe("ask or act", () => {
  it("hints only when there is nothing to go on", () => {
    expect(askHint("make it two", true)).toBeTruthy();
    expect(askHint("make it two", false)).toBeNull();
    expect(askHint("something nice", true)).toBeTruthy();
    expect(askHint("something spicy under 300", true)).toBeNull();
    expect(askHint("get me a light jain lunch", true)).toBeNull();
  });
});
