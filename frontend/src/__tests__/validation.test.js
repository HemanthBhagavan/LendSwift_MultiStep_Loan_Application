import { describe, expect, it } from "@jest/globals";

const isConditional = (loanType, amount) => loanType === "business" || Number(amount) >= 1500000;
const validAdditional = (choice, name = "", phone = "") => Boolean(choice) && (choice === "no" || (name && phone.length === 10));
const draftIsRecoverable = (draft, now) => Boolean(draft && draft.version === 1 && now - draft.savedAt <= 1000 * 60 * 60 * 24 * 15);

describe("LendSwift conditional validation", () => {
  it("adds the person step for business or large loans", () => {
    expect(isConditional("business", 50000)).toBe(true);
    expect(isConditional("personal", 1500000)).toBe(true);
    expect(isConditional("personal", 1499999)).toBe(false);
  });
  it("requires an explicit additional-person choice", () => {
    expect(validAdditional("", "", "")).toBe(false);
    expect(validAdditional("no")).toBe(true);
    expect(validAdditional("yes", "Mira", "9876543210")).toBe(true);
    expect(validAdditional("yes", "Mira", "123")).toBe(false);
  });
  it("expires drafts after fifteen days", () => {
    const now = Date.now();
    expect(draftIsRecoverable({ version: 1, savedAt: now - 1000 }, now)).toBe(true);
    expect(draftIsRecoverable({ version: 1, savedAt: now - 1000 * 60 * 60 * 24 * 16 }, now)).toBe(false);
    expect(draftIsRecoverable({ version: 2, savedAt: now }, now)).toBe(false);
  });
});