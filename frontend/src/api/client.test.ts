import { describe, expect, it } from "vitest";
import { errorMessage } from "./client";

describe("errorMessage", () => {
  it("passes the server's explanation through", () => {
    expect(errorMessage({ detail: "Only 21 trading days remain." }, 422)).toBe(
      "Only 21 trading days remain.",
    );
  });

  it("reads the first message of a validation error", () => {
    const body = { detail: [{ msg: "Value error, These do not look like ticker symbols: A B." }] };
    expect(errorMessage(body, 422)).toBe("These do not look like ticker symbols: A B.");
  });

  it("falls back to a plain sentence", () => {
    expect(errorMessage(null, 401)).toBe("Please sign in again.");
    expect(errorMessage(null, 500)).toMatch(/could not complete/);
  });
});
